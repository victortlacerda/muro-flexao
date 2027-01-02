# Muro de flexão no PLAXIS 2D

`PROGRAMA_PLAXIS.bat` abre a interface (http://127.0.0.1:8799, ou a porta seguinte livre). Pela linha de comando:
`python programa_plaxis.py --caso exemplos/exemplo_4m_plaxis.json --rodar` (sem `--rodar`, só o cálculo manual e a memória).

## Modelo
- O muro é um polígono de concreto (linear elástico, não poroso) com a forma real. Interfaces em todo lado que toca o solo; a da base tem material próprio (atrito e aderência base-solo).
- Fases: terreno natural na cota da base, muro, solo da frente, aterro em camadas, água final, sobrecarga em todo o terreno e Safety, sobrecarga só atrás do talão e Safety.
- Sob a base, o NA varia em linha reta da ponta ao talão (subpressão linear, como no cálculo manual).
- Esforços na parede, na ponta e no talão: equilíbrio das tensões nas interfaces (`muro/plaxis/esforcos.py`). O sinal de τ é o que fecha o equilíbrio do muro; a memória mostra o desequilíbrio.
- Armadura pela NBR 6118 com esses esforços.

## O que não vem do PLAXIS
FS separados de tombamento, deslizamento e capacidade de carga (o PLAXIS dá só o ΣMsf); empuxo escolhido; R informado.

## PLAXIS aberto
O app abre o seu próprio PLAXIS, com senha sorteada. Se já houver um aberto, ele não mexe e pede para fechar.

## Testes
- `testes/teste_esforcos_plaxis.py`: equilíbrio com tensões conhecidas. `testes/teste_plaxis_falso.py`: fluxo inteiro com um PLAXIS simulado.
- `testes/teste_geometria_plaxis.py`: 16 formas × 11 terrenos × 3 situações de água, sem lasca de solo e com a sobrecarga apoiada na malha.

## O que o PLAXIS real ensinou (2D 2024.2)
- Vértice na aresta do vizinho tem de existir nos dois polígonos. Senão o arredondamento cria lascas de solo junto ao muro.
- A Line load também é partida nesses vértices. Uma carga alguns centésimos de milímetro fora da superfície fica fora da malha e o PLAXIS a ignora sem avisar.
- No Staged construction o cluster muda de nome (`Soil_n_1`). O NA próprio é `WaterConditions.Conditions[fase] = "Custom level"` e `WaterConditions.Level[fase] = nível`.
- Trocar DeformCalcType para Safety devolve o Max steps a 100. Por isso ele é definido depois. A curva ΣMsf que ainda sobe no fim pede mais passos.
- Cada passo guardado na Safety ocupa cerca de 2,5 MB.
- O ΣMsf pode vir de uma ruptura pequena na borda da sobrecarga, longe do muro. O app percebe porque o topo do muro para de andar, e avisa na memória.
- Opções do otimizador, 26/12/2026: a equilibrada terminou (ΣMsf 1,74 com a sobrecarga em todo o terreno e 1,58 só atrás do talão). Na conservadora, com dente, a Safety com a sobrecarga
  em todo o terreno parou com LogInfo 110 em ΣMsf 2,49, também com Max iterations = 100. Só atrás do talão deu 1,45, de ruptura local na borda da sobrecarga.
- LogInfo 110 na Safety: os passos acabaram e o último não atingiu a precisão. O app recalcula com 1,5 vez o Max steps, até três vezes, e registra na memória. Falta rodar a conservadora com isso.
- Se no fim da curva o ΣMsf cai para um patamar em que o topo do muro não anda, a ruptura mudou de lugar: a tabela usa o menor e a memória mostra o valor de antes.
- Conferido em 24/12/2026: exemplo de 4 m (ΣMsf 1,69 e 1,54) e muro com dente, talude e água (1,64 e 1,66). O equilíbrio do muro pelas tensões das interfaces fecha com erro de 3 a 5% do peso.
- Pedido pela fase, o Output pode devolver outro passo que esteja carregado: as leituras usam o último passo. A escala automática de cores fica presa à de outra fase: o app fixa o máximo lido no passo. Conferido no PLAXIS real em 25/12/2026: números iguais e figuras certas.
