# Motion Studio Pro

Skill de agente para criar e editar vídeos no seu computador: aulas, Reels, gravações e animações para apresentações. Cada produção gera um projeto JSON editável e um MP4 verificável, com [Remotion](https://www.remotion.dev/), React e TypeScript.

Funciona com Claude Code, OpenAI Codex e Google Antigravity. Também pode ser usada direto pela linha de comando.

## O que faz

- **Criar (CREATE):** monta um vídeo a partir de um roteiro, com cenas parametrizadas, legendas e 2D/3D.
- **Editar (EDIT):** analisa uma gravação, propõe cortes e renderiza sem sobrescrever o original.
- **Combinar (HYBRID):** junta filmagem, áudio, animação e 3D.
- **Narrar:** voz em português com OneCore, Kokoro (local) ou ElevenLabs (opcional).
- **Produzir por referência:** avatar 2D com áudio, imagem recortada em baixo-relevo GLB e efeitos sobre gravações.
- **Curar:** galeria local para escolher fotografias e trechos de vídeo.
- **Conferir:** prévia, quadros, SRT e verificação técnica do arquivo final.

## Instalação

Precisa de Node.js 18 ou mais recente e npm 9 ou mais recente.

```bash
git clone https://github.com/lucasnasss/skill-motion-studio.git motion-studio
cd motion-studio
npm ci
npm run doctor
```

Para registrar a skill nos agentes (cria um link para esta pasta):

```powershell
.\scripts\install.ps1 -Scope User -Targets codex,claude,antigravity
```

No Linux ou macOS:

```bash
./scripts/install.sh --scope user --targets codex,claude,antigravity
```

Mais opções em [instalação e compatibilidade](references/installation.md).

## Primeiro vídeo

```bash
node scripts/motion-studio.mjs pipeline examples/pro2-a-create-vertical.json --out output/video.mp4
```

## Editar uma gravação

```bash
node scripts/motion-studio.mjs analyze entrada.mp4 --out output/analise.json
node scripts/motion-studio.mjs edit-plan entrada.mp4 --out projeto-edit.json --intensity dynamic --aspect 9:16
node scripts/motion-studio.mjs edit entrada.mp4 --out output/editado.mp4 --project projeto-edit.json
```

Revise o plano antes de renderizar quando os cortes puderem mudar o sentido da fala.

## Galeria de curadoria

```bash
python scripts/curation/gallery.py import "pasta do acervo" --sample 72
npm run curate -- serve
```

A galeria roda só no seu computador. Precisa de Python 3.10+, Pillow, FFmpeg, FFprobe e heif-convert. Veja o [guia da galeria](references/curadoria.md).

## Dependências opcionais

| Recurso | Precisa de |
|---|---|
| Imagem para 3D, avatar e efeitos | Python, Pillow 10.1+, FFmpeg e FFprobe no PATH |
| Transcrição | `faster-whisper` |
| Voz Kokoro ou ElevenLabs | [configuração da narração](references/narration.md) |
| Render 3D no Blender | Blender instalado |

## Desenvolvimento

```bash
npm run studio
npm run typecheck
npm test
```

## Documentação

- [Uso e comandos](references/usage.pt-BR.md)
- [Produção por referência](references/v4-manual.md)
- [Narração](references/narration.md)
- [Design e qualidade](references/design-and-quality.md)
- [Esquema do projeto](references/project.schema.json)
- [Instruções da skill](SKILL.md)

## Licença

O código é [MIT](LICENSE). O Remotion tem [licença própria](https://www.remotion.dev/docs/license/pricing), e alguns usos exigem licença paga. Veja os [avisos de terceiros](THIRD_PARTY_NOTICES.md).
