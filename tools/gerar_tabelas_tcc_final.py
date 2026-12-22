# Gera as tabelas da versão final do TCC em dados_tcc/ a partir de pdad_tipologia_cluster/resultados/M2_semEscadas_K3.
# Base: pdad_tipologia_cluster v1.1.0 (DOI 10.5281/zenodo.24950436). Ajuste R e D (caminhos) antes de rodar.
import pandas as pd, re, sys
R='/home/claude/pdad_tipologia_cluster/resultados/M2_semEscadas_K3/'
D='/home/claude/prototipo_tcc/dados_tcc/'
G={0:'A',1:'B',2:'C'}
# Tabela 9 (variância, nível domicílio) -- saida_18
rot={'agua_rede':'Água da rede','solucao_sanitaria_estruturada':'Solução sanitária estruturada','rua_pavimentada':'Rua pavimentada','possui_computador':'Computador','internet_banda_larga_fixa':'Banda larga fixa','internet_domiciliar':'Internet domiciliar','possui_automovel':'Automóvel','comodos_por_pessoa':'Cômodos por pessoa','log_renda_hh':'Logaritmo da renda per capita'}
rows=[]
for l in open(R+'saida_18.txt',encoding='utf-8'):
    p=l.split()
    if p and p[0]=='domicilio' and p[1] in rot:
        rows.append(dict(indicador=rot[p[1]],ra=float(p[2])*100,subpop=float(p[3])*100,segmento=float(p[6])*100,dentro=float(p[7])*100))
v=pd.DataFrame(rows).round(1); v=v.set_index('indicador').loc[list(rot.values())].reset_index()
v.to_csv(D+'tipologia_variancia.csv',index=False)
# ICC dos escores (segmento)
nome={'D1':'Bens duráveis (D1)','D2':'Trabalho e escolaridade (D2)','D3_Fisico_Habitacional_Territorial_MC_PC1':'Infraestrutura pública (D3 PC1)','D3_Fisico_Habitacional_Territorial_MC_PC2':'Condição da moradia (D3 PC2)','D4':'Conectividade (D4)'}
icc=[]
for l in open(R+'saida_18.txt',encoding='utf-8'):
    p=l.split()
    if p and p[0]=='segmento' and p[1].startswith('D'):
        k=p[1]; n=[x for kk,x in nome.items() if k.startswith(kk) and (kk!='D3' )]
        n=nome['D3_Fisico_Habitacional_Territorial_MC_PC1'] if 'PC1' in k and k.startswith('D3') else nome['D3_Fisico_Habitacional_Territorial_MC_PC2'] if k.startswith('D3') else nome[k[:2]]
        icc.append(dict(componente=n,r2_ra=float(p[2])*100,r2_sub=float(p[3])*100,icc_ra=float(p[5])))
pd.DataFrame(icc).round(2).to_csv(D+'tipologia_icc_escores.csv',index=False)
# Moran (Queen e k-NN) -- saida_03
mor=[];rm={'D1_Bens_Duraveis_MC_PC1':'Bens duráveis (D1)','D2_Humano_Trabalho_MC_PC1':'Trabalho e escolaridade (D2)','D3_Fisico_Habitacional_Territorial_MC_PC1':'Infraestrutura pública (D3 PC1)','D3_Fisico_Habitacional_Territorial_MC_PC2':'Condição da moradia (D3 PC2)','D4_Tecnologico_Conectividade_MC_PC1':'Conectividade (D4)','agua_rede':'Água da rede','rua_pavimentada':'Rua pavimentada','solucao_sanitaria_estruturada':'Solução sanitária estruturada','log_renda_domiciliar_pc':'Renda domiciliar per capita (log)'}
on=False
for l in open(R+'saida_03.txt',encoding='utf-8'):
    if 'AUTOCORRELAÇÃO ESPACIAL GLOBAL' in l: on=True; continue
    if on and l.startswith('RAs por'): break
    p=l.split()
    if on and len(p)>=4 and p[0] in rm:
        viz='Queen' if p[1]=='Queen' else 'k-NN (k=4)'
        mor.append(dict(variavel=rm[p[0]],vizinhanca=viz,I=float(p[-2]),p=float(p[-1])))
pd.DataFrame(mor).to_csv(D+'tipologia_moran.csv',index=False)
pd.read_csv(R+'joincount.csv').round(4).to_csv(D+'tipologia_joincount.csv',index=False)
# AF D4 por RA (e demais componentes)
af=pd.read_csv(R+'af_componentes.csv'); af['grupo']=af.G.map(G)
af=af.rename(columns={'a01ra':'ra','D1_Bens_Duraveis_MC_PC1':'D1','D2_Humano_Trabalho_MC_PC1':'D2','D3_Fisico_Habitacional_Territorial_MC_PC1':'D3_PC1','D3_Fisico_Habitacional_Territorial_MC_PC2':'D3_PC2','D4_Tecnologico_Conectividade_MC_PC1':'D4'}).drop(columns='G')
af.round(3).to_csv(D+'tipologia_af_componentes.csv',index=False)
# apoio por grupo (Tabela 19)
a=pd.read_csv(R+'apoio_prop.csv'); a=a[a.by.isin(['Cluster_K3','ALL'])].copy()
a['grupo']=a.grupo.map(lambda x: G.get(int(float(x)),x) if x!='Total' else 'Total')
a=a.drop(columns='by'); a.round(6).to_csv(D+'tipologia_apoio_grupo.csv',index=False)
kw=pd.read_csv(R+'apoio_kw.csv'); kw.round(4).to_csv(D+'tipologia_apoio_kw.csv',index=False)
print(v,pd.DataFrame(icc),pd.DataFrame(mor).head(6),a.head(4),af.head(3),sep='\n')
