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
- **Ainda não rodado no PLAXIS real.** A conferir: lado da interface (`MuroPlaxis.LADO`), nomes dos resultados das interfaces, NA por cluster (Custom level), troca de solo por concreto (muro com dente) e Coarseness factor.
