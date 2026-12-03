# Plano inicial · Piloto Run Epoch do módulo 03

> **Para agentes de implementação** · Após aprovação da [spec](../specs/2026-12-03-run-epoch-pilot-design.md), use `superpowers:executing-plans` e atualize as tarefas com os caminhos e comandos confirmados na revisão alvo.

**Objetivo** · Preparar a validação do primeiro marco conforme a spec.

**Arquitetura** · A proposta reaproveita os contratos e os pontos de entrada descritos na spec. O primeiro passo confirma o mapa de arquivos antes de definir alterações.

## Tarefas

- [ ] **Vincular implementação ao PR #12**. Conferir o diff e registrar commit inspecionado, contrato dos comandos e campos das fixtures no checklist do piloto.
- [ ] **Reproduzir o preflight offline**. Rodar `python -m unittest discover -s tests -v` na revisão do PR que contém a CLI. Rodar os comandos de fixture descritos no PR e guardar códigos de saída e versões.
- [ ] **Congelar o desenho do piloto**. Registrar hashes, split protegido, métricas, teto e duração. Revisar com amostra sintética e marcar o piloto como aguardando aprovação.
- [ ] **Avaliar um candidato autorizado**. Registrar o ID da execução, normalizar o resultado via fluxo do PR #12 e aplicar seu portão. Encerrar com decisão humana e registro dos créditos observados.

## Registro da validação

Registrar revisão, ambiente, comando ou procedimento, resultado, localização da evidência e pendências. A aprovação da spec e o preenchimento deste plano precedem a implementação.
