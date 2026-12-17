# AKP analyse kind + contains — Implementation Plan

> **For agentic workers:** execução inline nesta sessão (usuário aprovou implementar). TDD por tarefa.

**Goal:** A skill `akp-analyse` classifica `kind`, marca monorepo/submodules e grava composição com `contains`; Next `pages/api` deixa de virar `api:<app>`.

**Architecture:** `type: service` + `id: svc:` permanecem. `kind` e tags vão no frontmatter (promovidos a `attrs`). Rel nova `contains` no schema SDG. Retrieve/viewer tratam `contains` como runtime. Protocolo vive na skill e no `report-template.md`.

**Tech Stack:** Python (pytest, PyYAML, jsonschema), TypeScript/Vitest no viewer, Markdown das skills.

## Global Constraints

- Não criar `type: frontend` nem `id: fe:`.
- Não exigir `kind` no `validate_knowledge.py`.
- Não reanalisar corpus CVC nesta entrega.
- Não reusar `owns` para composição.
- Não inventar playbook CVC.

---

### Task 1: Contrato `contains` + `kind` no grafo

**Files:**
- Modify: `skills/akp-knowledge/contracts/sdg.schema.json`
- Modify: `skills/akp-knowledge/contracts/frontmatter.md`
- Modify: `skills/akp-knowledge/scripts/build_graph.py`
- Modify: `skills/akp-knowledge/scripts/retrieve_knowledge.py`
- Test: `skills/akp-knowledge/scripts/tests/test_sdg_catalog_load.py`
- Test: `skills/akp-knowledge/scripts/tests/test_retrieve_knowledge.py`
- Test: `skills/akp-knowledge/scripts/tests/test_build_graph_catalog.py`

- [ ] Testes RED: `contains` em REL_TYPES; classify → runtime; `kind` promovido
- [ ] Implementar schema + ATTR_PROMOTE + RUNTIME_RELATIONS + KNOWN_EDGE_TYPES
- [ ] Pytest verde

### Task 2: Viewer — `contains` na banda runtime

**Files:**
- Modify: `packages/viewer/src/data/egoGraph.ts`
- Modify: `packages/viewer/src/components/DetailPanel.tsx`
- Modify: `packages/viewer/src/layout/elkLayout.ts`
- Test: `packages/viewer/src/data/egoGraph.test.ts`

- [ ] Teste: hub `contains` filho → banda runtime, não focus
- [ ] RUNTIME inclui `contains`; visual distinto de `owns`

### Task 3: Skill + template analyse

**Files:**
- Modify: `skills/akp-analyse/SKILL.md`
- Modify: `skills/akp-analyse/report-template.md`
- Modify: `skills/akp-knowledge/SKILL.md`

- [ ] Protocolo de kind / tags / contains / Next routes
- [ ] Template §3 e write checklist
- [ ] Anti-padrões explícitos
