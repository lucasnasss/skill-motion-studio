# Galeria local

Na pasta da Motion Studio, execute `python scripts/curation/gallery.py import "pasta do acervo" --sample 72` e depois `npm run curate -- serve`. Abra o endereço de loopback informado. Python 3.10+, Pillow, FFmpeg, FFprobe e heif-convert devem estar disponíveis. O diretório padrão do projeto é `.motion-studio/ma-2026`, fora dos assets do renderer. Use `--project` antes do subcomando para escolher outro diretório privado.

A importação amostral distribui 50–100 itens entre formatos e nomes ordenados. Na reexecução, o catálogo existente é reaberto sem ampliar a seleção. Os originais são lidos por referência. O catálogo SQLite guarda miniaturas JPEG limitadas a 96 KiB cada, caminhos, etiquetas, decisão editorial e intervalo em segundos relativo ao MP4 original. Prévias de vídeo têm até 12 segundos e são produzidas sob demanda. É possível navegar pelo vídeo inteiro alterando o início da prévia e aprovar um intervalo mais longo. A interface mostra separadamente o intervalo proposto e a prévia.

Use as etiquetas de época, acontecimento e turma para organizar o material manualmente. Decisões e limites de trecho persistem após fechar o navegador. A aprovação editorial nesta galeria não dispara montagem, render ou análise facial. Para encerrar o servidor, use Ctrl+C no terminal que o iniciou.

Para acrescentar todas as fotografias de uma pasta, use `python scripts/curation/gallery.py import "pasta do acervo" --all-photos`. A importação adiciona apenas caminhos novos; preserva revisões e vídeos já catalogados. O álbum abre nas fotografias e guarda a posição neste navegador. As setas navegam; A e R salvam a decisão e avançam. Em Informações, selecione etiquetas e edite os campos. Em Ver miniaturas, os filtros permitem rever decisões e abrir a sequência de vídeos.
