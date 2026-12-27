# Karaokê MIDI

Tira a voz do cantor de uma música, mantém os instrumentos e os backing vocals e cria um MIDI com a letra sincronizada. Roda no seu computador, sem internet; a música não é enviada para lugar nenhum.

## Instalar (Windows 10 ou 11, 64 bits)

1. **[Baixe o ZIP](https://github.com/Douglaslopes24/karaoke-midi/archive/refs/heads/main.zip)** (1,2 GB).
2. Clique nele com o botão direito e escolha **Extrair tudo**.
3. Na pasta extraída, abra `BAIXAR` e dê dois cliques em `Instalar-Karaoke-MIDI.exe`. A pasta `dados` precisa ficar ao lado dele.

Tudo vem junto: não precisa instalar Python nem baixar modelos. Ocupa cerca de 1,7 GB (deixe 6 GB livres durante a instalação; depois pode apagar o ZIP e a pasta extraída); recomendado ter 8 GB de memória.

O instalador não tem assinatura digital paga, então o Windows pode mostrar "O Windows protegeu o computador". Clique em **Mais informações** e depois em **Executar assim mesmo**.

**Já tem o programa instalado?** Feche-o e abra o [atualizador](https://github.com/Douglaslopes24/karaoke-midi/raw/main/BAIXAR/Atualizar-Karaoke-MIDI.exe) (menos de 1 MB). As músicas já feitas continuam lá.

## Usar

1. Arraste a música para a janela.
2. Escolha o idioma. Se tiver a letra, cole: ela sai sem erros.
3. Espere. O resultado abre sozinho.

| Aba | O que dá para fazer |
|---|---|
| Karaokê | Cantar com a letra na tela, acordes, voz guia e tela cheia (F11) |
| Mixer | Volume de cada instrumento; instrumento e volume de cada trilha do MIDI |
| Letra | Corrigir texto e tempo, colar a letra certa, sincronizar de ouvido (F8) |
| Exportar | MIDI, KAR, MP3, WAV, vídeo MP4, letra, cifra e faixas separadas |

Embaixo ficam o tom, a velocidade e a chave **Áudio / MIDI**, que mostra como o MIDI vai soar. Tom e velocidade também valem para os arquivos exportados.

## Karaokê com pontuação

Na aba Exportar, marque **Karaokê que dá nota**. Copie para a pasta do karaokê os dois arquivos juntos, sem mudar os nomes: `Música - playback.txt` e `Música - playback.mp3`. É o formato UltraStar: toca o som original e vale pontos. O `.kar` e o `.mid` também levam a melodia da voz e valem pontos, mas tocam com som de MIDI.

Para músicas feitas antes da versão 2.1, basta abrir e exportar de novo.

## Limites

- MIDI guarda notas, não som: nele os backing vocals viram um coro ("aah") cantando as notas, sem palavras. No MP3 e no vídeo eles são os originais.
- Violão/guitarra e piano/teclado têm trilha própria. Sanfona, metais, cordas e outros ficam juntos em "Outros instrumentos".
- Notas, acordes e letra são detectados automaticamente e têm erros. Confira antes de usar profissionalmente.

## Para desenvolvedores

`python -m pytest tests` roda os testes. `instalador/montar.py` gera o instalador a partir do Linux (veja o começo do arquivo). Os modelos ficam em `modelos/` ou na pasta indicada por `KARAOKE_MIDI_MODELOS`. Licenças em `instalador/LICENCAS.txt`.
