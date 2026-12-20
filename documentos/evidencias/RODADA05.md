# Rodada 05 — Alpha.5 candidata
Data: 19/12/2026. Base: 80b3973ed45636b257d6db490e323ebc88a3f9a1.
- Regressão anterior: 17/17 passou.
- Regressão ampliada: 23/23 passou.
- Fluxo Qt nativo: passou (imagem sintética, PNG).
- Fluxo Qt TSK: passou (imagem sintética, chamada externa simulada).
- Binários TSK reais: indisponíveis localmente; apt sem acesso a pacote e privilégios. CI proposta com FAT16 real, mtools e TSK.
- Capturas locais reais de Qt (dados sintéticos); a captura 04 usa TSK simulado.
- Rollback: commit 80b3973ed45636b257d6db490e323ebc88a3f9a1 preservado no histórico. Não substituir a main.
- Segurança: somente leitura de imagem regular pelo adaptador; conteúdo exportado em .bin, jamais executado. Limites monitorados, não sandbox completa.
- Pendências: validação CI real, PhotoRec/TestDisk, imagens particionadas, outros motores, recuperação multimídia, aprendizagem, instalador e mídia física.

- Primeira CI push 50563493050: Windows 22/23, falha na comparação lexical de caminhos (alias 8.3 RUNNER~1 vs runneradmin), não na exportação; Linux cancelado por fail-fast. Corrigido teste para comparar identidade de diretório com samefile e desativado fail-fast. Nova CI pendente.
