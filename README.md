# Karaokê MIDI

Tira a voz do cantor de uma música, mantém os instrumentos e os backing vocals e cria um MIDI com a letra sincronizada. Roda no seu computador, sem internet; a música não é enviada para lugar nenhum.

## Instalar (Windows 10 ou 11, 64 bits)

1. **[Baixe o ZIP](https://github.com/Douglaslopes24/karaoke-midi/archive/refs/heads/main.zip)** (1,5 GB).
2. Clique nele com o botão direito e escolha **Extrair tudo**.
3. Na pasta extraída, abra `BAIXAR` e dê dois cliques em `Instalar-Karaoke-MIDI.exe`. A pasta `dados` precisa ficar ao lado dele.

Tudo vem junto: não precisa instalar Python nem baixar modelos. Ocupa cerca de 2,1 GB (deixe 7 GB livres durante a instalação; depois pode apagar o ZIP e a pasta extraída); recomendado ter 8 GB de memória.

O instalador não tem assinatura digital paga, então o Windows pode mostrar "O Windows protegeu o computador". Clique em **Mais informações** e depois em **Executar assim mesmo**.

**Já tem o programa instalado?** Feche-o e abra o [atualizador](https://github.com/Douglaslopes24/karaoke-midi/raw/main/BAIXAR/Atualizar-Karaoke-MIDI.exe) (menos de 1 MB). Na primeira vez ele baixa mais 300 MB, com a IA que encaixa a letra. As músicas já feitas continuam lá.

## Usar

1. Arraste a música para a janela.
2. Escolha o idioma. Se tiver a letra, cole: ela sai sem erros.
3. Espere. O resultado abre sozinho.

| Aba | O que dá para fazer |
|---|---|
| Karaokê | Cantar com a letra na tela, acordes, voz guia e tela cheia (F11) |
| Mixer | Volume de cada instrumento; instrumento e volume de cada trilha do MIDI |
| Letra | Corrigir texto e tempo, colar a letra certa, sincronizar com a voz por IA ou de ouvido (F8) |
| Exportar | MIDI, KAR, MP3, WAV, vídeo MP4, letra, cifra e faixas separadas |

Embaixo ficam o tom, a velocidade e a chave **Áudio / MIDI**, que mostra como o MIDI vai soar. Tom e velocidade também valem para os arquivos exportados.

## Karaokê com pontuação

Na aba Exportar, marque **Karaokê que dá nota**. Copie para a pasta do karaokê os dois arquivos juntos, sem mudar os nomes: `Música - playback.txt` e `Música - playback.mp3`. É o formato UltraStar: toca o som original e vale pontos. O `.kar` e o `.mid` também levam a melodia da voz e valem pontos, mas tocam com som de MIDI.

Para músicas feitas antes da versão 2.1, basta abrir e exportar de novo.

## Letra no tempo certo

Uma IA ouve as vozes e põe cada palavra no instante em que ela é cantada. O melhor resultado vem de colar a letra certa: assim ela só precisa achar o tempo. Em músicas feitas antes da versão 2.3, abra a aba Letra e clique em **Sincronizar com a voz**; se faltarem os refrões, clique em **Ouvir de novo**.

## Placa de vídeo

A separação das faixas, a parte mais pesada, usa a placa de vídeo quando ela tem DirectX 12 (NVIDIA, AMD ou Intel). No começo de cada música o programa confere se a placa dá o mesmo resultado e se compensa; se não, segue pelo processador. Enquanto ela trabalha, a tela mostra "(placa de vídeo)" ao lado da etapa. A letra e as notas são sempre feitas no processador, em segundo plano e com prioridade baixa.

## Limites

- MIDI guarda notas, não som: nele os backing vocals viram um coro ("aah") cantando as notas, sem palavras. No MP3 e no vídeo eles são os originais.
- Violão/guitarra e piano/teclado têm trilha própria. Sanfona, metais, cordas e outros ficam juntos em "Outros instrumentos".
- Notas, acordes e letra são detectados automaticamente e têm erros. Confira antes de usar profissionalmente.

## Para desenvolvedores

`python -m pytest tests` roda os testes. `instalador/montar.py` gera o instalador a partir do Linux (veja o começo do arquivo). Os modelos ficam em `modelos/` ou na pasta indicada por `KARAOKE_MIDI_MODELOS`. Licenças em `instalador/LICENCAS.txt`.
