# Muro de flexão (GEO5 2024, Cantilever Wall)

Calcula à mão um muro de arrimo de flexão em concreto armado: empuxos, tombamento, deslizamento, tensões na base,
capacidade de carga e armaduras (NBR 6118). Gera a memória de cálculo em HTML, com croquis em escala e vista 3D.

- As 16 formas de muro e as 11 de terreno do GEO5, escolhidas por figura, com os nomes de campo de lá.
- As cotas verdes do desenho são editáveis. A vista 3D gira com o mouse.
- **Em desenvolvimento:** a conferência automática no Cantilever Wall do GEO5.

Uso:

- `PROGRAMA_GEO5.bat`: abre a interface no navegador (http://127.0.0.1:8791).
- `python programa_geo5.py --caso exemplos/exemplo_4m.json`: calcula e grava a memória em `resultados/`.
- `python testes/teste_calculo.py`: testes do cálculo, com as 176 combinações de muro e terreno.

## Hipóteses do cálculo manual

- A terra entre o tardoz e o plano vertical do fim do talão trabalha com o muro.
- Empuxo ativo nesse plano: Rankine com terreno horizontal ou de inclinação única; com terreno quebrado, a maior cunha
  plana sobre o terreno real (`muro/cunha.py`), comparada com uma busca independente em `testes/cunha.py`.
- Base com dente ou inclinada: a base de cálculo vai da ponta ao ponto mais fundo no fim do talão.
- Com sobrecarga, são verificadas duas situações (só atrás do talão e em todo o terreno); vale o menor FS.
- Capacidade de carga por Vesić, ou informada pelo usuário.
- Não verifica fissuração, ancoragem, armadura secundária, dimensionamento do dente nem estabilidade global.
