# MU Alerta 2

Avisa no Telegram quando um personagem seu morre no Last MU, com:

- o **print** da tela na hora em que aparece "Fulano matou Ciclano";
- **quem matou** (lido da frase na parte de baixo da tela);
- o **horário** da morte;
- o **mapa e as coordenadas** (lidos do título da janela, por exemplo "Karutan (36,167)").

Não precisa do Discord. Ele só olha a imagem de cada janela do jogo, como um olho: não lê a memória do jogo e não manda teclas.

## Como ele percebe a morte

1. A cada meio segundo ele olha a bola de HP de cada janela.
2. Quando a bola fica vazia por 1,5 s, ele toca o som e pisca a janela.
3. Depois ele fica até 12 s lendo a faixa de baixo da tela, esperando a frase "X matou <seu personagem>" aparecer.
4. Quando a frase aparece, ele tira o print naquele instante e manda tudo no Telegram. Se a frase não aparecer (morte para monstro), manda o print do momento da morte com "quem matou: não apareceu na tela".

Frases de morte de outros personagens são ignoradas: só conta a que tem o nome do personagem daquela janela.

## Outros avisos

- **HP baixo:** quando o HP passa abaixo de 30% (no máximo 1 aviso por minuto por personagem).
- **Cliente fechou ou caiu.**
- **Comandos no Telegram** (só do seu chat): `/status`, `/print`, `/print KamiK`, `/print 2`, `/pausar`, `/retomar`, `/ajuda`.
- Cada morte fica no `relatorio_mortes.csv` e o print na pasta `mortes`.

## Instalar (primeira vez)

1. Copie esta pasta para o PC, por exemplo para dentro de `Área de Trabalho\MU_ALERTA`. Se ficar junto do `mu_alerta_morte.py` antigo, ele aproveita o token e o chat do Telegram de lá.
2. Rode **"1 - Instalar.bat"** (precisa do Python, que você já tem).
3. Feche o alerta antigo (a janela preta), para os dois não avisarem a mesma morte.
4. Rode **"2 - Abrir MU Alerta.bat"**. Na primeira vez abrem duas telas:
   - **Configurações:** confira o token do bot e o ID do chat e clique em "Mandar mensagem de teste".
   - **Calibrar:** com um personagem logado e **HP cheio**, clique em Capturar e siga os 5 passos na própria tela (topo e fundo da bola de HP, um pedaço fixo da moldura, a faixa da frase de morte e, se quiser, o número do HP).
5. Pronto: o ícone vermelho fica perto do relógio. Clique com o botão direito nele para ver o status, pausar, calibrar, abrir os prints ou ligar "Iniciar com o Windows".

## Conferir sem precisar morrer

- **"Teste ao vivo.bat"** mostra o HP que ele está lendo em cada janela, atualizado a cada segundo.
- Na mesma tela, **"Testar a frase num print salvo..."** lê a frase de morte de um print seu (por exemplo, um print do momento em que "XXCRAZYXX matou Kamila" aparece). Se ele ler o nome certo, a parte de quem matou está calibrada.

## Gerar o programa .exe

Rode **"Gerar EXE.bat"**. Ele cria o **"MU Alerta.exe"** nesta pasta. O .exe não abre janela preta e não precisa dos .bat. Os arquivos `config.json` e `calibracao.json` ficam ao lado dele.

## Cuidados

- **Não minimize** as janelas do MU: minimizada, o jogo para de desenhar e não há o que ler. Pode deixar atrás de outras janelas.
- Mudou a resolução das janelas? Calibre de novo.
- O nome de quem matou depende do leitor de texto (OCR) que já vem no Windows. Se o Windows não tiver o idioma inglês ou português instalado, os avisos chegam sem o nome.
- O token do bot fica só no `config.json` do seu PC. Não mande esse arquivo para ninguém.

## Arquivos

| Arquivo | Para que serve |
|---|---|
| `main.py` e `mu_alerta\` | o programa |
| `config.json` | suas opções (criado pelo painel) |
| `calibracao.json` | a calibração (criada pela tela Calibrar) |
| `mu_alerta.log` | registro do que aconteceu, para achar problemas |
| `tests\` | testes da lógica (rodam com `python -m pytest tests`) |
