# Muro de flexão (GEO5 2024, Cantilever Wall)

Calcula à mão um muro de arrimo de flexão em concreto armado: empuxos, tombamento, deslizamento, tensões na base,
capacidade de carga e armaduras (NBR 6118). Gera a memória de cálculo em HTML, com croquis em escala.

**Em desenvolvimento:** a conferência automática no Cantilever Wall do GEO5 ainda não está pronta.

- `PROGRAMA_GEO5.bat`: abre a interface no navegador (http://127.0.0.1:8791).
- `python programa_geo5.py --caso exemplos/exemplo_4m.json`: calcula e grava a memória em `resultados/`.
- `python testes/teste_calculo.py`: testes do cálculo.

## Hipóteses do cálculo manual

- Terreno de trás horizontal e face da frente vertical; o engrossamento da parede fica no lado da terra.
- Empuxo ativo de Rankine no plano vertical que passa pelo fim do talão.
- Com sobrecarga, são verificadas duas situações (só atrás do talão e em todo o terreno); vale o menor FS.
- Capacidade de carga por Vesić, ou informada pelo usuário.
- Ainda não verifica fissuração, ancoragem, armadura secundária, dente na sapata nem estabilidade global.
