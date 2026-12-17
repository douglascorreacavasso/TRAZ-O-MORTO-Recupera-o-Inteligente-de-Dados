# TRAZ O MORTO — Traz de volta
**TRAZ DE VOLTA · Recuperação inteligente de dados** — nome de apresentação provisório conforme a última orientação; repositório original preservado.
Autor e idealizador: Douglas Corrêa Cavasso.

Aplicação desktop local Windows x64, alpha 0.1.0-alpha.3. Fluxo único: escolher unidade ou imagem → varrer → selecionar → recuperar em destino seguro. Ferramentas contextuais, não um painel de 36 bancadas na abertura.

## Executar para desenvolvimento
Python 3.11/3.12: `python -m pip install -r requirements.txt`; `python -m programa`. Testes: `python -m unittest discover -s testes -v`.
Primeiro teste com imagens de disco artificiais. A leitura direta de volumes Windows é experimental e depende de administrador, alinhamento e identificação dos discos físicos; não homologada em máquina real. Não instale nem execute a partir da mídia de origem. Para mídia com falha física, pare e trabalhe sobre uma imagem criada por especialista. Não é possível recuperar bytes sobrescritos ou descartados por TRIM.
Nesta alpha: recuperação candidata FAT16/FAT32 da raiz de volume (nome curto parcial, somente clusters livres em todas as FATs, hipótese contígua); carving PNG/JPEG como varredura adicional ou fallback para imagem sem FAT reconhecida. Limite de 32 MiB/arquivo e 2.000 candidatos por varredura. NTFS experimental: apenas arquivos residentes sem nome de fluxo, registros apagados na primeira extensão da MFT, com validação USA; sem dados não residentes, partições, FAT12, exFAT, subpastas FAT ou nomes longos FAT. Carving também encontra arquivos existentes, não comprova exclusão. Resultados não significam identidade comprovada. Sem PhotoRec, TestDisk ou IA integrado ainda. Tema Necromante: vidro azul abissal, verde espectral, ametista e prata; ícone SVG original. Nenhum instalador publicado.
[Arquitetura e etapas](documentos/ARQUITETURA.md) · [Protocolo universal](https://github.com/douglascorreacavasso/DOCUMENTA-O-BASE/blob/main/PROTOCOLO.md) · [PTSA](https://github.com/douglascorreacavasso/DOCUMENTA-O-BASE/blob/main/PTSA_PROTOCOLO_V1.0.md).
