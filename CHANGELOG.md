# Histórico
## 0.1.0-alpha.1 — 17/12/2026
- Fundação de interface azul translúcida, ícone SVG próprio e fluxo direto.
- Carving experimental PNG/JPEG em imagem e volume Windows somente leitura, verificação e exportação exclusiva.
- Testes sintéticos e workflow propostos; homologação física, instalador e integrações pendentes.

## 0.1.0-alpha.2 — rodada 02
- FAT16/32 raiz, hipóteses contíguas, verificação de cópias FAT e nome parcial.
- Varredura profunda contextual preserva resultados, deduplicação por offset/tamanho/hash.
- Corrige dependência EGL ausente no CI Ubuntu da alpha.1; nova execução pendente.

## 0.1.0-alpha.3 — rodada 03
- CI alpha.2 aprovada Windows e Linux (8 testes de núcleo + inicialização gráfica).
- NTFS inicial: MFT residente, fixup USA, nome Unicode, sem gravação na origem.
- Tema Necromante, ícone disco/caveira/seta, decoração espectral discreta, vidro azul e ametista.
- Três testes adicionais de NTFS; CI desta versão pendente.

## 0.1.0-alpha.4 — rodada 04
- Alpha.3 CI aprovada Windows/Linux (11 testes e smoke gráfico).
- exFAT experimental: raiz, boot checksum, entry-set checksum, bitmap livre e stream contíguo.
- Falhas de leitura bloqueiam recuperação e nova varredura profunda até reiniciar a análise.
- Quatro novos testes exFAT e teste de fluxo Qt com três capturas reais da fixture. Nova CI pendente.

## 0.1.0-alpha.5 — candidata, 19/12/2026
- Integração TSK opcional no fluxo Qt, com proveniência de inode, hash, limite de sondagens, cancelamento e exportação segura em .bin.
- Mantém os quatro motores anteriores e o CLI TSK, rejeita metadados de inode inválidos, extração alterada e sobrescrita.
- 23 testes de núcleo, dois fluxos Qt locais aprovados (TSK simulado). CI Linux com teste TSK real de exclusão e recuperação FAT16; Windows com regressão e TSK simulado. Resultados remotos pendentes.
- Sem instalador, sem homologação física.

## 0.1.0-alpha.6 candidata — 20/12/2026
- Integra PhotoRec (PNG/JPEG) e TestDisk (diagnóstico somente) em imagem de volume copiada para destino confirmado; hash de origem, cópia e resultados, deduplicação, limites e cancelamento.
- CLI e menu contextual Qt; 30 testes locais e 3 fluxos Qt aprovados. CI Linux executa TSK/PhotoRec/TestDisk reais; Windows cobre regressão e orquestração simulada.
- Alpha.5 preservada em commit 0014786332b541f12bf609ea294c4c84b65e8a1b. Sem instalador ou homologação física.
