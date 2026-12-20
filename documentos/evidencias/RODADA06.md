# Rodada 06 — Alpha.6 candidata (20/12/2026)
- Base Alpha.5: commit 0014786332b541f12bf609ea294c4c84b65e8a1b, CI 50563625225 aprovada Windows/Linux. Linux TSK real recuperou 660 bytes de FAT16 apagado e preservou hash de origem.
- Novo módulo CGSecurity usa cópia temporária de imagem regular no destino autorizado; jamais passa a origem ao processo externo. PhotoRec exporta PNG/JPEG validados em .bin com hash e relatório; TestDisk diagnostica, sem escrita de partição.
- Segurança: limites monitorados, não sandbox; ferramentas externas de fornecedor confiável, apenas imagens, não volumes físicos. Imagem de volume até 512 MiB. A identificação física do destino de imagens depende da confirmação do operador.
- Teste local 30/30; Qt nativo, TSK e CGSecurity com subprocessos externos simulados. CI Linux configura teste real dos três motores; Windows não homologa binários externos reais.
- Rollback: Alpha.5 permanece no histórico, main não alterada, PR #1.
- CI Linux push 50648805980 (primeira candidata c384297): 30/30, TSK real e CGSecurity real aprovados. PhotoRec recuperou PROVA.PNG (573 bytes, SHA-256 0604151139cf53828ab52aaa3904729a92f836544353be7019407f197923720a) e PROVA.JPG (5730 bytes, SHA-256 78145a017b86776489478b59edcdc1c94b4259e80606b8d5d878bf7cbf5ac831); TestDisk diagnosticou FAT; imagem preservada.
- Refinamento de UI: resultados PhotoRec já exportados aparecem na tabela com proveniência e tooltip de caminho; não são enviados novamente a um recuperador. Fluxos Qt locais reexecutados (passaram).

- Pacote Windows candidato: Inno Setup, PyInstaller, ícone ICO produzido do SVG original, teste de instalação/reinstalação/desinstalação e captura instalada via CI. Sem atualização automática, assinatura ou homologação física.
