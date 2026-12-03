# Plano de implementação · Piloto Run Epoch do módulo 03

> Executar tarefa por tarefa com `superpowers:executing-plans` após revisão da [spec](../specs/2026-12-03-run-epoch-pilot-design.md). As caixas registram trabalho futuro.

**Objetivo** · Conduzir um ciclo completo, do gate offline à decisão humana de avaliar uma variante experimental.

**Arquitetura e stack** · Python, unittest e CLI do PR #12. Um painel Future AGI realiza o epoch autorizado; a evidência normalizada volta ao gate local.

## Restrições e pontos de revisão

- O PR #12 é pré-requisito de implementação, ainda precisa ser conferido e incorporado pelo fluxo normal. Dados sintéticos até revisão explícita de outra fonte.
- Treino, validação e teste protegido usam IDs distintos. Baseline e candidato usam o mesmo split de comparação e o mesmo avaliador.
- Créditos, tempo, revisão, regressões protegidas e melhoria mínima são definidos antes do disparo.

## Marcos para implementação

### 1. Validar a implementação de referência

**Arquivos** · PR #12: `docs/FUTURE-AGI-EPOCH.md`, `src/evals_lab/epoch.py`, `epoch_cli.py`, `tests/test_epoch.py`.

- [ ] Registrar SHA do PR #12, inspecionar a revisão e instalar localmente com `python -m pip install -e .` num ambiente isolado.
- [ ] Executar `python -m unittest discover -s tests -v`. Reproduzir a validação com `evals-lab-epoch plan --plan examples/epoch-plan.json --output reports/epoch-plan.json`.
- [ ] Rodar o comando `review` documentado no PR #12 com `examples/epoch-evidence.json`, e capturar o relatório e o exit code.
- [ ] Em cópia descartável das fixtures, verificar versão alterada, splits sobrepostos, custo ausente e regressão protegida.

### 2. Congelar manifesto e aprovação

**Arquivos** · `examples/epoch-plan.json` como referência de schema e manifesto local redigido.

- [ ] Nomear baseline, candidatos permitidos e splits por IDs estáveis, com hashes e versões por arquivo.
- [ ] Registrar métrica, direção do ganho, valor mínimo, teto de créditos, duração máxima e casos protegidos.
- [ ] Rodar `evals-lab-epoch plan` sobre o manifesto do piloto e guardar o resultado associado ao SHA.
- [ ] Solicitar decisão de executar o piloto pelo canal do responsável, registrando a versão do manifesto e a autorização.

### 3. Coletar e avaliar o epoch

**Arquivos** · `docs/FUTURE-AGI-EPOCH.md`, evidência bruta local e JSON normalizado do contrato.

- [ ] Abrir um único epoch autorizado no painel e copiar ID, versão e timestamps. Se limite for atingido, encerrar conforme o fluxo do provedor.
- [ ] Normalizar custos e resultados por caso. Avaliar a variante e o baseline contra os mesmos IDs. Usar o split protegido somente na revisão final.
- [ ] Aplicar `evals-lab-epoch review` e registrar resultado, consumo disponível e regressões. Se faltar medição, manter a decisão pendente.
- [ ] Registrar decisão humana, justificativa e SHA. Se a variante falhar, manter referência e evidência para diagnóstico.

## Evolução após o marco

| Próxima fase | Pré-condição e entrega |
| --- | --- |
| Repetição controlada | Repetir com a configuração aprovada para medir variância e confirmar ganho. |
| Ampliação de portfólio | Definir por módulo um dataset, baseline e gate antes de consumir novos créditos. |
| Operação recorrente | Só propor automação após comprovar custo, qualidade, retenção e rollback com o responsável. |

## Encerramento e reversão

Aceite exige manifesto reproduzível, testes offline, estados de revisão explícitos e resultado vinculado ao piloto. Na ausência de acesso ou autorização, concluir o preflight e manter epoch e promoção pendentes.
