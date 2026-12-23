import dash
from data_pipeline_tcc import bayes

dash.register_page(__name__, path='/incentivos', name='Incentivos à produção (protótipo)')

if bayes():
    from pages._incentivos_conteudo import layout  # noqa: F401  (registra também os callbacks)
else:
    from pages._tcc_guard import indisponivel
    layout = indisponivel("Incentivos à produção · modelo bayesiano (protótipo)")
