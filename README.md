# Muro de flexão (GEO5 2024, Cantilever Wall)

Calcula à mão um muro de arrimo de flexão em concreto armado: empuxos, tombamento, deslizamento, tensões na base,
capacidade de carga e armaduras (NBR 6118). Gera a memória de cálculo em HTML, com croquis em escala e vista 3D.

- As 16 formas de muro e as 11 de terreno do GEO5, escolhidas por figura, com os nomes de campo de lá.
- As cotas verdes do desenho são editáveis. A vista 3D gira com o mouse.
- Conferência no Cantilever Wall do GEO5 pelo botão do app (cerca de 4 minutos): preenche muro, materiais, terreno, água, solo da frente, fundação e barras, lê o relatório e compara na tela e na memória.

Uso:

- `PROGRAMA_GEO5.bat`: abre a interface no navegador (http://127.0.0.1:8791).
- `python programa_geo5.py --caso exemplos/exemplo_4m.json`: calcula e grava a memória em `resultados/`.
- `python testes/teste_calculo.py`: testes do cálculo, com as 176 combinações de muro e terreno.
- `PROGRAMA_PLAXIS.bat`: o mesmo muro no PLAXIS 2D (ver `PLAXIS.md`).

## Estabilidade global no Slide

O botão "Verificar estabilidade global" monta o modelo do Slide 6.0 com a seção, os solos, o nível d'água e as cargas do projeto e o abre
pronto para calcular. O muro entra como Infinite Strength. O módulo fica na pasta `slide_global`, separado do app; o adaptador é
`muro/para_slide.py`. Teste sem abrir o Slide: `python testes/teste_slide_global.py`.

Testado no Slide 6.0 real em 26/12/2026: o botão abriu o modelo na janela, e 12 modelos com busca circular foram calculados. No círculo crítico, o Bishop do
Slide ficou de 0,0 a 0,8 % acima do refeito à parte com os dados do arquivo, menos com água livre na frente (19 %), porque o Slide conta o peso e o empuxo
dessa água. No exemplo, a busca não circular deu FS menor que a circular (Spencer 2,18 contra 2,43): rode as duas.

## Otimizador (opcional)

Aba separada, em `muro/otimizador.py` e `interface/otimizador.js`; o resto do app funciona igual sem ela. O usuário dá a faixa de cada medida
do muro, da sapata e do dente, e o app calcula todas as combinações com o cálculo manual.

- **Folga:** valor obtido / valor exigido − 1. A folga do muro é a menor entre tombamento, deslizamento, capacidade de carga, x/d e cortante.
- **Econômica:** menor volume de concreto, ou menor custo se os três preços forem dados. **Conservadora:** maior folga. **Menor base:** sapata mais curta.
- **Equilibrada:** na curva consumo × folga, o ponto mais afastado da reta entre a econômica e a conservadora.
- Exigências opcionais: folga mínima, largura máxima da base e resultante no núcleo central.
- O estudo entra na memória como apêndice, só se for pedido.
- Teste: `python testes/teste_otimizador.py`.

## Hipóteses do cálculo manual

- A terra entre o tardoz e o plano vertical do fim do talão trabalha com o muro.
- Empuxo ativo nesse plano: Rankine com terreno horizontal ou de inclinação única; com terreno quebrado, a maior cunha
  plana sobre o terreno real ou o plano inclinado do talão ao muro, o que der mais (`muro/cunha.py`), comparada com uma busca independente em `testes/cunha.py`.
- Base com dente ou inclinada: a base de cálculo vai da ponta ao ponto mais fundo no fim do talão.
- Com sobrecarga, são verificadas duas situações (só atrás do talão e em todo o terreno); vale o menor FS.
- Capacidade de carga por Vesić, ou informada pelo usuário.
- Não verifica fissuração, ancoragem, armadura secundária, dimensionamento do dente nem estabilidade global.

## Conferência com o GEO5
Os casos estão em `testes_geo5/lote.py`. `testes_geo5/recomparar.py <pasta>` refaz as comparações com os relatórios guardados, sem abrir o GEO5.

Diferenças de método, também explicadas na memória:
- **Água atrás do muro:** o GEO5 usa o peso submerso da terra sobre o talão, desconta a subpressão e não soma o peso da água sobre o talão. Os FS dele saem menores, e o momento no talão, maior.
- **Ponta e talão:** os momentos saem dos dois planos de empuxo, e cada seção fica com o maior. Com a resultante do lado do talão, a ponta usa a tensão média da base, como no GEO5.
- **Muro com console:** o GEO5 aplica o empuxo deslocado de v3 para a frente.
- **Terreno quebrado:** o GEO5 usa só o plano inclinado; o cálculo manual fica com o maior empuxo.
- **Muro com dente:** o FS ao deslizamento é o menor entre o plano horizontal da base e o plano até o fundo do dente. Com o dente no fim do talão (x3 = 0), o GEO5 usa só o plano inclinado até o fundo do dente e dá FS bem maior; a tabela da memória compara esse mesmo plano.
- **Terreno com trecho de 0 m:** o GEO5 não aceita nas formas prontas; o app usa a tabela de pontos (forma 11).
- **Repouso com terreno quebrado:** tensão ativa da cunha vezes K0/Ka, os dois com a inclinação β.
- **Terreno que desce atrás do muro:** a terra mais alta sobre o talão entra no empuxo, e a parcela vertical para cima é descontada do peso.
- **Plano inclinado do talão (`muro/plano.py`):** o tombamento e o deslizamento também são calculados pelo método do GEO5, e vale o menor FS. A regra do ângulo e as funções vêm do app do muro de gravidade.
