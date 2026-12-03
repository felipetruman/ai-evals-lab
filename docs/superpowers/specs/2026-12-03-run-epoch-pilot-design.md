# Piloto Run Epoch do módulo 03

**Status** · Proposta inicial para revisão, 2026-12-03.

## Contexto e objetivo

O [PR #12](https://github.com/felipetruman/ai-evals-lab/pull/12) propõe CLI offline, fixtures e portão de revisão. A branch principal ainda tem o fluxo offline descrito no [README](../../../README.md). A primeira decisão do piloto é saber se um candidato merece avaliação humana com dados reservados e custo mensurável.

## Abordagens e desenho proposto

| Abordagem | Consequência |
| --- | --- |
| Apenas fixtures offline | Confirma contrato e bloqueios com custo zero, sem medir comportamento do serviço. |
| Um epoch real após preflight | Mede custo e qualidade sob um orçamento aprovado, após referência offline reproduzível. |

Proposta para revisão: validar o contrato do PR #12 primeiro e abrir um único piloto no painel somente após aprovação. Congelar hash e versão de cada split (treino, validação e teste protegido), versão do baseline, candidatos permitidos e regressões protegidas. O operador define teto de créditos, limite de duração e critério mínimo de melhoria antes de autorizar. O split protegido fica fora da otimização e só é usado para avaliação final. Dados sintéticos são o padrão do piloto.

## Critérios de aceitação

1. A CLI rejeita manifesto alterado, sobreposição de splits, saída fora de orçamento e evidência incompleta.
2. O manifesto e a evidência normalizada identificam versões, splits, referência, candidato, contagem de casos e custo disponível. Custo ausente impede aprovação.
3. O baseline e o candidato usam o mesmo conjunto de avaliação. Uma regressão protegida impede promoção mesmo quando a média melhora.
4. O relatório registra separadamente testes offline, execução real e decisão humana. Ganho, consumo e seleção ficam pendentes até existir evidência.

## Limites e decisão pendente

Lançamento, consumo de créditos e promoção exigem aprovação específica. O piloto reaproveita o PR #12.
