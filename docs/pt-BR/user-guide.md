# Manual do Vulcan Celox

> Gerado por `scripts/manual_md.py` a partir de `vulcan_celox/web/help/conteudo.json`, o mesmo conteúdo da tela Ajuda do app (⌘?). Não edite este arquivo à mão.

## Sumário

- [Primeiros passos](#primeiros-passos): O que o Vulcan Celox faz e como começar em poucos passos.
- [Sites PHP](#projetos-php): Sites do Lerd: abrir, trocar PHP, HTTPS, logs e terminal.
- [Lerd](#lerd): O ambiente que roda PHP, nginx, banco e HTTPS dos sites.
- [Projetos Node](#node): Next.js, Vite, Supabase local e vínculo com a Vercel.
- [Código](#codigo): A árvore inteira de um projeto e o que está sendo escrito no disco, ao vivo.
- [Terminais e sessões](#terminais): Abas, painel de baixo e a memória de cada sessão.
- [Depuração e logs](#depuracao): Dumps, queries, exceções e o laravel.log.
- [Agentes](#agentes): Sessões do Claude Code e do Codex lidas do disco.
- [Uso e custo](#custo): Tokens e custo estimado por dia, projeto, modelo e sessão.
- [Prompts](#prompts): Instruções prontas que você manda ao agente com um clique.
- [Harness](#harness): Contrato, itens e handoff que os agentes seguem.
- [Tarefas, post-its, tags e índice](#organizar): O que fica registrado de cada projeto.
- [Configurações](#configuracoes): O que aparece na barra lateral e os ajustes do app, numa tela só.
- [Atalhos de teclado](#atalhos): Os atalhos que mais economizam tempo.
- [Segurança e privacidade](#seguranca): O que o app lê, o que grava e o que nunca faz.
- [Perguntas frequentes](#perguntas-frequentes)

<a id="primeiros-passos"></a>

## Primeiros passos

*O que o Vulcan Celox faz e como começar em poucos passos.*

O app tem tema claro e escuro: escolha em **Configurações**, em Aparência. A área do terminal fica escura nos dois, com a cor de cada aba.

O Vulcan Celox é um painel para quem programa sozinho com agentes de código. Ele junta num lugar só os sites PHP que o **Lerd** roda no seu Mac, os projetos Node (Next.js, Vite e afins), os terminais de cada projeto e as sessões do **Claude Code** e do **Codex**.

![Visão geral com sites PHP, projeto Node, tarefas e o painel de terminal](../../vulcan_celox/web/img/manual/visao-geral.png)

1. **Ligue o Lerd.** O ponto verde no alto, à direita, e no item Lerd da barra lateral indica que o nginx está rodando. O texto ao lado mostra o DNS `.test` e a versão do PHP. Sem o Lerd, projetos Node e agentes funcionam do mesmo jeito.
2. **Encontre seus projetos.** Sites registrados no Lerd aparecem sozinhos. Projetos Node entram pelo + da seção Projetos Node, ou pelas sugestões tiradas das pastas onde seus agentes trabalharam.
3. **Deixe o app ler as sessões dos agentes.** Ele lê os arquivos do Claude Code e do Codex do disco, linha por linha, sem chave de API e sem escrever nada nessas pastas.
4. **Abra um terminal num projeto** com ⌘T. Os comandos, tarefas, post-its, tags e a saída recente dele ficam guardados como memória da sessão, em Markdown.

A tela **Início** abre junto com o app: confere esses passos sozinha e explica, em cartões, o que cada item faz. O passo do Lerd é opcional: **Instalar** mostra o comando oficial e o roda num terminal à vista, e **Não uso** dispensa o passo. Marque **Não mostrar esta tela ao iniciar** para o app deixar de abrir nela. Ela continua no item Início da barra lateral, e você pode reativá-la em Configurações.

<a id="projetos-php"></a>

## Sites PHP

*Sites do Lerd: abrir, trocar PHP, HTTPS, logs e terminal.*

Cada site do Lerd aparece na Visão geral e na seção Sites da barra lateral, com domínio `.test`, versão de PHP e HTTPS. Clicar num site abre a página dele, com abas para terminal, tarefas, post-its, logs, depuração e harness.

- **Adicionar site:** o + da seção Sites liga uma pasta a um domínio (`lerd link`) ou registra uma pasta cheia de projetos (`lerd park`). O Lerd grava `.php-version` na pasta ao registrar.
- **Trocar PHP, HTTPS ou Node do site:** pela página do site. Ações que constroem imagem rodam numa aba de terminal, com a saída à vista.
- **Compartilhar:** abre um túnel público e mostra o endereço quando ele aparece na saída.
- **Remover:** desregistra o site do Lerd, e ele deixa de ser servido. A pasta fica, a menos que você escolha mandá-la para a Lixeira.

Os sites são do Lerd. O app só chama a CLI e a API do próprio Lerd e nunca edita os arquivos globais dele.

<a id="lerd"></a>

## Lerd

*O ambiente que roda PHP, nginx, banco e HTTPS dos sites.*

O **Lerd** é um ambiente de desenvolvimento PHP de código aberto (licença MIT). Ele roda nginx, PHP-FPM, DNS para `.test`, banco de dados e certificados HTTPS em contêineres, sem você configurar servidor web na mão. O Vulcan Celox é o painel por cima dele.

![Tela Lerd com componentes, serviços e versões de PHP](../../vulcan_celox/web/img/manual/lerd.png)

- **Item Lerd na barra lateral:** o ponto mostra o estado (verde rodando, rosa parado, cinza ausente). A tela tem Ligar, Parar e Painel do Lerd.
- **Serviços:** banco, Redis e outros, com ligar e parar.
- **PHP:** versões instaladas, extensões, Xdebug e seis ajustes comuns do php.ini, gravados pelo próprio `lerd php:ini`.
- **Node do Lerd:** versões que o Lerd gerencia para os sites PHP com front em JavaScript.
- **Iniciar com o app:** o botão de raio, no alto, liga o Lerd junto com o Vulcan Celox. Vem desligado: o Lerd é opcional e só é preciso para sites PHP e Laravel.

O Laravel Valet também funciona como alternativa. O Herd é comercial e não é usado.

<a id="node"></a>

## Projetos Node

*Next.js, Vite, Supabase local e vínculo com a Vercel.*

Projetos Node não usam o Lerd. O app lê o `package.json`, descobre o gerenciador pelo lockfile (pnpm, npm, yarn ou bun), o framework pelas dependências e a porta provável, e mostra o Supabase local e o vínculo com a Vercel.

![Página de um projeto Next.js com scripts, Supabase local e dados do projeto](../../vulcan_celox/web/img/manual/node-projeto.png)

1. Clique no + da seção **Projetos Node** e escolha a pasta raiz, onde fica o `package.json`. Nada é gravado nela.
2. Na página do projeto, **Rodar** abre uma aba de terminal e digita `pnpm run dev` (ou o gerenciador do projeto). A aba aparece no painel de baixo.
3. Quando o servidor mostra o endereço local, o botão **Abrir no navegador** aparece.
4. **Parar** manda Ctrl-C para a aba do próprio projeto. A aba continua aberta com a saída.

- **Supabase local:** com `supabase/config.toml` no projeto, os botões rodam `supabase start`, `status` e `stop` num terminal, e Abrir Studio leva ao painel local.
- **Vercel:** o app só mostra se a pasta está vinculada (`.vercel/project.json`). Deploy e logs ficam no painel da Vercel ou no `vercel` do terminal.
- O app nunca abre o `.env` do projeto e não fala com a Vercel nem com o Supabase remoto.

<a id="codigo"></a>

## Código

*A árvore inteira de um projeto e o que está sendo escrito no disco, ao vivo.*

A tela **Código** mostra a árvore inteira de uma pasta e acompanha o que é escrito no disco, por agente ou por qualquer outro programa, sem precisar de sessão. É só leitura: nada aqui escreve no projeto. A aba Código de uma sessão de agente continua existindo e mostra só o que aquela sessão tocou.

1. Abra pela barra lateral, ou pelo botão **Abrir em Código** na página de um site, de um projeto Node ou de uma sessão. Sites, projetos Node e pastas de sessões aparecem sozinhos na lista; **Abrir pasta** acrescenta outra.
2. Clique num arquivo, ou use as setas e Enter. Até 12 abas ficam abertas, e cada pasta lembra as suas.
3. Deixe **Acompanhando** ligado para o visor ir ao arquivo que acabou de mudar. Qualquer gesto na árvore ou no visor pausa, e um clique no botão volta, indo à última mudança.

- **Marcas:** A, M e D dizem o que é novo, alterado ou apagado desde que a tela abriu, comparando com uma foto do disco. Pasta recolhida com mudança dentro ganha um ponto. Arquivo apagado continua à vista, com um aviso.
- **Quem escreveu:** o ponto colorido e a barra de baixo dizem o agente só quando a sessão daquela pasta registrou a mesma edição em até 60 s. Sem esse registro aparece **Mudança no disco**. O registro pode chegar um pouco depois da escrita, e a marca é atualizada.
- **Diff contra o Git:** compara com o último commit.
- **Marcas do Git:** numa pasta com Git, cada arquivo mostra **M** (alterado desde o último commit), **U** (novo, fora do Git) ou **D** (apagado do disco, ainda no Git, riscado). A pasta recolhida ganha um ponto quando tem algo marcado dentro, e a branch aparece acima da árvore. As marcas ao vivo ficam por cima. O app lê o índice do Git e compara tamanho e data com o disco, sem rodar `git status`: um arquivo só tocado também aparece como **M**.
- **Ir para arquivo** (⌘P, ou Ctrl+Shift+P fora do Mac) filtra pelo nome. A lupa busca texto nos arquivos do Git; sem Git, a tela diz que a busca precisa dele.
- **Recusas:** a pasta pessoal inteira, a raiz do disco, a pasta de dados do app e as dos agentes não abrem. `.env`, chaves e credenciais aparecem na árvore, mas o conteúdo não é exibido. Arquivo acima de 1 MB, binário e link para fora da pasta também não abrem.
- **Limites:** mudança em pasta ignorada só aparece com a pasta aberta. Acima de 20 mil itens, só as pastas abertas e o arquivo aberto são observados, e a barra de baixo avisa. Em sistema de arquivos de rede, a data de modificação pode não ser confiável.

<a id="terminais"></a>

## Terminais e sessões

*Abas, painel de baixo e a memória de cada sessão.*

Cada terminal é uma sessão. Ele abre na pasta escolhida, com um tema de cor que identifica a sessão. No diálogo de novo terminal, escolha Claude Code, Codex ou só o shell para aquela aba: a escolha não passa para as próximas. Cada diálogo começa em shell. Com a opção de não perguntar a pasta, as novas abas abrem diretamente em shell; ⇧⌘T volta a mostrar o diálogo.

- **Terminais na barra lateral:** a lista reúne os PTYs vivos. Use o nome para focar uma aba e o botão ao lado para editar nome e cor. Abra **Histórico** para consultar as sessões encerradas.
- **Código da sessão:** abra pela aba de terminal global ou de um site. **Arquivos** mostra a árvore e as mudanças salvas desde a abertura. Use **Arquivo** para ler o texto completo ou veja o diff contra HEAD. A leitura manual pausa os saltos do acompanhamento.
- **Codex:** escreva no rascunho, escolha e confirme a aba de destino. Use **Copiar prompt** e **Abrir terminal**. Confira se o campo do Codex está em primeiro plano, cole e pressione Enter na CLI. Se você confirmar outro destino, o texto fica com o destino anterior e o aviso mostra o ID dele com **Trazer**; só o clique traz o texto. Um rascunho escrito antes de a aba ter pasta continua no campo quando a pasta é aberta. **Rascunhos desta janela** guarda o texto até a janela fechar ou recarregar.
- **Nome e cor:** selecione uma aba e use Nome e cor para identificá-la. A cor da aba é independente da paleta do shell.
- **Portas:** a aba mostra as portas que os processos dela abriram, como `:5173 +2`, na barra de abas e na lista de sessões. O clique abre `http://localhost:<porta>` no navegador. Só os processos da própria aba contam.
- **⌘T** abre um terminal novo; **⌘J** mostra ou esconde o painel de terminal de baixo, nas telas que ainda não mostram um terminal.
- **Comandos rápidos** do projeto (composer, artisan, npm) ficam na barra do terminal.
- **Memória:** enquanto o terminal está aberto, o app mantém um arquivo Markdown com os comandos digitados, tarefas, post-its, tags e as últimas 2.000 linhas da saída. Senhas e chaves reconhecidas ficam gravadas como `[segredo]` (`[secret]` em inglês e `[secreto]` em espanhol), e o que você digita num pedido de senha oculto não é registrado. O reconhecimento é por padrão, então um segredo incomum pode passar, e no Windows o pedido oculto não pode ser detectado. Depois de fechar, o arquivo aparece em Sessões recentes e no Índice.
- **Destacar:** uma aba pode virar janela própria e voltar depois.

<a id="depuracao"></a>

## Depuração e logs

*Dumps, queries, exceções e o laravel.log.*

A tela **Depuração** (⇧⌘E) mostra o que chega pela ponte de dumps do Lerd: `dump()`, queries, logs e exceções, agrupados por requisição, com aviso de query repetida. A aba Logs do site lê o `storage/logs/laravel.log` por nível.

Na sessão de um agente, o painel **Depuração no período** mostra só o que aconteceu enquanto o agente trabalhava, com um resumo que pode ser copiado e que passa antes por uma limpeza de segredos.

<a id="agentes"></a>

## Agentes

*Sessões do Claude Code e do Codex lidas do disco.*

A tela **Agentes** lista as sessões do Claude Code e do Codex desta máquina, com projeto, branch, título ou primeiro pedido, arquivos tocados e estado (ativa, parada, em loop). Clicar numa sessão abre o resumo, com abas Código, Arquivos, Comandos e Linha do tempo.

![Lista de sessões de agentes com projeto, branch e atividade](../../vulcan_celox/web/img/manual/agentes.png)

- **Quem espera por você:** a aba ganha um anel e a barra lateral mostra quantas sessões terminaram o turno ou podem estar esperando. O aviso some ao focar a aba ou abrir a sessão, e ⌘⇧U vai para o mais recente. "Talvez esperando" é uma suposição: a ferramenta pode só estar demorando. Programas que avisam pelo terminal (OSC 9, 99 e 777, ou o sino) também acendem o anel, e o texto que o programa escreveu fica só dentro do app, na aba. Com a janela sem foco, o app manda um aviso do sistema genérico: agente, projeto e estado, ou só "Uma aba do terminal pediu atenção". No macOS, o ícone do Dock mostra o número e pula se o macOS recusar os avisos; no Linux, o aviso sai pelo notify-send. Para ligar ou desligar, use ⌘K e busque "Aviso do sistema".
- **Histórico de agentes:** busca em tudo o que os agentes fizeram, por texto, arquivo ou comando.
- **Branches e worktrees:** em que branch cada agente está trabalhando, para não misturar trabalho.
- **Retomar:** abre um terminal na pasta da sessão e executa o comando de retomada do agente.
- **Pareamento:** o terminal que abriu um agente fica ligado à sessão dele, para os prompts saírem preenchidos. No Codex a ligação é por pasta e horário: duas sessões abertas quase juntas na mesma pasta ainda podem trocar de aba. Subagentes e o app desktop do Codex não se ligam a abas.

**⌘-clique em caminho.** No terminal, com ⌘ pressionado, caminhos como `a/b.py`, `/abs/b.py`, `b.py:12` e `b.py(12)` viram links, se o arquivo existir dentro de uma pasta conhecida. Com sessão pareada, abre na aba Código, na linha. Sem sessão, abre no editor. Pasta abre no Finder. Caminho relativo conta a partir da pasta da sessão ou da pasta em que a aba abriu: depois de um `cd`, ele pode não ser encontrado.

**Navegar por pedido.** ⌘⇧↑ e ⌘⇧↓ saltam entre os pedidos. No terminal, cada Enter numa aba com agente vivo vira uma marca, sem desenhar nada na tela. Se o agente usar a tela inteira do terminal, não há histórico para navegar, e o app avisa uma vez. Na sessão, a **Linha do tempo** agrupa por pedido, com arquivos e comandos, e cada arquivo editado leva ao diff daquele pedido.

**Estado do PR.** Por padrão o app estima pelos comandos da sessão e diz isso na tela. Ligue "Consultar o estado do PR no GitHub" em Configurações para ver número, rascunho, estado e checagens pelo seu próprio `gh`. Essa opção usa a rede só para essa consulta.

**Aba Código.** Dentro de uma sessão, a aba **Código** mostra os arquivos que o agente tocou, com a marca de novo, editado, lido ou apagado. Você vê o arquivo com realce de sintaxe ou o diff: de uma edição, de um pedido inteiro ou contra o último commit, lado a lado ou unificado. ⌘F busca no arquivo. Numa sessão ativa o visor segue o agente, abrindo cada arquivo editado e rolando até o trecho. Rolar, clicar ou selecionar texto pausa, e **Voltar a seguir** retoma. Nas abas pareadas, o botão **Código** da barra acima do terminal leva direto para cá.

![Aba Código com a árvore de arquivos e o diff de uma edição lado a lado](../../vulcan_celox/web/img/manual/codigo.png)

O visor só lê: nada é editado no app. Ele abre arquivos dentro da pasta da sessão, até 1 MB, e não mostra binários nem nomes sensíveis como `.env`, chaves e credenciais. O conteúdo das edições vem do registro do agente, então some quando o agente apaga a sessão antiga.

O app só lê esses arquivos, linha por linha. Ele nunca escreve em `~/.claude` nem em `~/.codex`. A única exceção são os hooks de pareamento e de atenção, que você instala de propósito com `--instalar-hook`, editando `~/.claude/settings.json` com backup.

<a id="custo"></a>

## Uso e custo

*Tokens e custo estimado por dia, projeto, modelo e sessão.*

A tela **Uso e custo** soma os tokens que cada turno dos agentes gastou e estima o custo pelo preço público da API de cada modelo, por dia, projeto, modelo e sessão. O botão Copiar CSV leva os números para uma planilha.

![Uso e custo com barras por dia separadas por agente e tabelas por projeto](../../vulcan_celox/web/img/manual/uso-e-custo.png)

O valor é uma **estimativa no preço da API**. Quem usa plano de assinatura paga outro valor. Modelo sem preço conhecido aparece sem custo, nunca como zero. Os preços podem ser trocados no arquivo `precos.json` da pasta de dados do app.

<a id="prompts"></a>

## Prompts

*Instruções prontas que você manda ao agente com um clique.*

Prompts são instruções que você manda sempre para o agente: trabalhar em passos pequenos, revisar antes do commit, limites da tarefa. Cada cartão diz o que o prompt faz e mostra os dados que ele usa, como **Branch: main**, já preenchidos com a sessão atual.

1. **Clique no cartão.** Abre o compositor ao lado, com um campo para cada dado (projeto, branch, pasta, sessão) e a prévia do texto com os valores destacados.
2. **Confira ou ajuste os campos.** A prévia muda enquanto você digita. Campo vazio aparece em âmbar e bloqueia o envio até ser preenchido.
3. **Clique em Enviar ao terminal** (ou ⌘Enter). O texto entra no campo do agente como colagem, **sem apertar Enter**: confira no terminal e envie você.
4. **Sem terminal pareado, ou com o agente já fechado naquela aba,** o texto não é colado: assim ele não cai no shell. O compositor oferece retomar a sessão num terminal. Copiar continua disponível para colar em outro lugar com ⌘V.

![Tela Prompts com cartões e o compositor aberto](../../vulcan_celox/web/img/manual/prompts.png)

- Prompts globais ficam na pasta de dados do app; os do projeto ficam em `.vulcan/prompts` dentro do projeto e sobrescrevem o global de mesmo id. Os caminhos aparecem no diálogo Novo prompt.
- No cabeçalho do arquivo, `descricao` define o texto do cartão e `icone` o ícone. Sem `descricao`, o cartão usa a primeira frase do prompt.
- Prompts fixados (`pin: true`) aparecem na barra do terminal. Na aba pareada a um agente, um clique cola o texto, também sem Enter.

<a id="harness"></a>

## Harness

*Contrato, itens e handoff que os agentes seguem.*

O harness é o contrato com itens verificáveis, o estado da execução e o handoff que os agentes leem para retomar o trabalho. A aba **Harness** de cada site mostra o contrato ativo, a barra de itens (feito, em andamento, bloqueado, pendente), o próximo item e o último commit verde.

![Aba Harness com barra de itens, item bloqueado e handoff](../../vulcan_celox/web/img/manual/harness.png)

- **Copiar prompt de retomada:** texto pronto para o agente continuar do item certo.
- **Instalar harness:** num projeto sem harness, cria o formato mínimo depois de mostrar a lista exata de arquivos. Nada é sobrescrito; em `CLAUDE.md` ou `AGENTS.md` existente entra só um bloco marcado.
- **Novo contrato:** formulário que grava `.vulcan/tasks/<id>.md`, sempre com APROVAÇÃO pendente até você aprovar no arquivo.

<a id="organizar"></a>

## Tarefas, post-its, tags e índice

*O que fica registrado de cada projeto.*

- **Tarefas:** por site ou globais, com prazo e estado. As abertas aparecem na Visão geral.
- **Post-its:** clique numa nota para editá-la numa janela. Use **Ir para o terminal** para voltar à aba vinculada ou **Ver no Histórico** se a sessão estiver encerrada. Uma nota sem vínculo pode ser associada a um terminal aberto no mesmo escopo.
- **Tags:** marcam sessões, tarefas e notas para achar depois.
- **Índice:** lista em Markdown de todas as sessões; cada item abre a memória da sessão. A documentação com IA é opcional, só por clique, e usa a sua própria chave da Anthropic, cadastrada em Configurações e guardada no cofre de senhas do sistema.

<a id="configuracoes"></a>

## Configurações

*O que aparece na barra lateral e os ajustes do app, numa tela só.*

- **Barra lateral:** marque o que quer ver. Vale para os itens do menu e para as listas abaixo dele (Sessões, Sites e Projetos Node). O que você esconder continua na busca (⌘K), e **Mostrar tudo** desfaz. Configurações não pode ser escondida, para você sempre poder voltar.
- **Barra recolhida:** o botão no alto da barra, ou ⌘B, deixa só os ícones, num trilho estreito; passe o mouse para ver o nome. Sessões, Sites e Projetos Node viram um ícone cada, que abre a lista num menu. A escolha fica guardada; sem escolha, a janela abaixo de 1000 px já abre recolhida.
- **Aparência:** tema (Sistema, Claro ou Escuro) e idioma: Português (Brasil), English (US) ou Español (España). Troque em Configurações ou pela busca ⌘K. A interface e os menus do macOS acompanham a escolha sem fechar os terminais; o conteúdo criado por você permanece como está.
- **Ao iniciar:** mostrar ou não a tela de abertura, ligar o Lerd junto com o app, e perguntar a pasta ao abrir um terminal.
- **Avisos e rede:** notificação quando um agente espera por você, consulta do estado do PR no GitHub (vem desligada) e aviso de versão nova (vem ligado, no máximo uma vez por dia, só lê o número da versão). Dá para desligar cada um.
- **Backup e segredos:** **Fazer backup** salva todos os dados do app num .zip fora da pasta de dados. Vão tarefas, post-its, tags, memórias, prompts, preferências e o índice dos agentes, mas não a chave da Anthropic, que fica no sistema. O arquivo não é criptografado. **Conferir** lê o .zip sem extrair nada e mostra data, versão, tamanho e quanto há de cada coisa; só então **Restaurar** aparece, e nunca para um arquivo com erro. A troca acontece quando você reabre o app, e os dados atuais ficam na pasta `.restauros`. As **Cópias de restauração** listam essas pastas, e cada uma pode ir para a Lixeira. **Mascarar** reescreve as memórias gravadas antes de a máscara existir, e não tem volta.
- **Chave da Anthropic:** usada só quando você pede uma documentação com IA.
- **Sobre:** a versão instalada, se existe uma mais nova e a pasta com os seus dados. O app nunca baixa nem instala nada sozinho: o botão abre a página da versão.

<a id="atalhos"></a>

## Atalhos de teclado

*Os atalhos que mais economizam tempo.*

| Atalho | Faz |
|--------|-----|
| `⌘K` | Buscar sites PHP, tarefas, post-its, tags e comandos |
| `⌘T` | Terminal novo |
| `⇧⌘T` | Terminal novo perguntando a pasta |
| `⌘J` | Mostrar ou esconder o painel de terminal |
| `⌘B` | Recolher a barra lateral num trilho de ícones, ou abri-la de novo |
| `⌘⇧U` | Ir para o aviso de agente mais recente |
| `⌘F` | Buscar no terminal |
| `⇧⌘P` | Prompts |
| `⇧⌘E` | Depuração |
| `⌘1 a ⌘5` | Visão geral, Terminais, Tarefas, Post-its e Tags |
| `⌘P` | Ir para um arquivo na tela Código |
| `⌘?` | Ajuda |

<a id="seguranca"></a>

## Segurança e privacidade

*O que o app lê, o que grava e o que nunca faz.*

- O servidor interno só atende em `127.0.0.1`, com um token por execução. Nada fica exposto na rede.
- Sessões dos agentes: só leitura, linha por linha. O app nunca escreve em `~/.claude`, `~/.codex` ou nos arquivos de configuração deles, exceto o hook de pareamento que você instala de propósito, com backup.
- Pastas e arquivos de memória vão para a Lixeira. Tarefas, post-its e tags são apagados do app; só a última tarefa apagada pode ser desfeita.
- Em pasta de projeto, o app só escreve quando você pede: arquivos novos de harness, contrato e prompt, sem sobrescrever, e um bloco marcado em `CLAUDE.md` ou `AGENTS.md` existente. A memória dos terminais fica na pasta de dados do app, com os segredos reconhecidos mascarados ao gravar; a documentação com IA envia à Anthropic só esse texto mascarado.
- O `.env` dos projetos nunca é aberto.
- A chave da Anthropic, se você cadastrar uma, fica no cofre de senhas do sistema (Keychain no macOS) e só é usada quando você clica para documentar uma sessão.

<a id="perguntas-frequentes"></a>

## Perguntas frequentes

**Para que serve o Lerd?**

É o ambiente que roda seus sites PHP e Laravel nesta máquina: domínio `.test`, versão de PHP por projeto, banco e HTTPS local, sem configurar servidor na mão. É opcional: terminais, agentes e projetos Node funcionam sem ele. Instale pelo Início, se quiser (macOS e Linux).

**Preciso do Lerd para usar o app?**

Não. Sem Lerd nem Valet o app abre em modo local: projetos Node, terminais, agentes, prompts, tarefas e notas funcionam. Só a parte de sites PHP fica limitada.

**Meu projeto é Next.js com Supabase e Vercel. O app ajuda?**

Sim. Adicione a pasta em Projetos Node: o app liga e para o servidor de desenvolvimento num terminal à vista, mostra a porta, roda `supabase start` e `stop` e indica se a pasta está vinculada à Vercel.

**O Lerd está parado. Como ligo?**

Clique em Ligar na tela Lerd, ou no botão de play no alto. A primeira vez pode levar alguns minutos, se o Lerd precisar baixar imagens. Para ligar sempre junto com o app, use o botão de raio.

**Cliquei em Rodar e não vi nada.**

O script roda numa aba do painel de terminal de baixo. Se o painel estiver escondido, aperte ⌘J. A aba tem o nome do projeto e do script.

**O servidor diz que a porta já está em uso.**

Outro processo usa a mesma porta, muitas vezes um `dev` antigo esquecido. Pare o script pela página do projeto ou feche a aba antiga. O app não mata processo por porta: só manda Ctrl-C para as abas do próprio projeto.

**Como faço backup dos meus dados?**

Em Configurações, Backup e segredos, escolha a pasta e clique em Fazer backup. Sai um .zip com tudo, menos a chave da Anthropic. Ele não é criptografado, então guarde-o em lugar seguro. Para voltar, escolha o arquivo, clique em Conferir, depois em Restaurar, e reabra o app.

**Apareceu o aviso de que o servidor local parou.**

O aviso mostra o código de saída e a última linha do erro. Ver log abre o arquivo `logs/servidor-erro.log` da pasta de dados, e Reiniciar servidor sobe outro sem fechar o app. Os terminais abertos morrem junto: a memória fica, e eles voltam como encerrados, com Retomar. O registro de cada execução fica em `logs/servidor.log`, sempre mascarado.

**Uma senha que apareceu no terminal fica gravada?**

O app mascara o que reconhece antes de gravar a memória, e não registra o que você digita num pedido de senha oculto. O reconhecimento é por padrão e pode deixar passar um segredo incomum. Memórias antigas só são mascaradas pelo botão Mascarar, em Configurações. O índice dos agentes não é mascarado: ele repete o que já está nos arquivos do Claude Code e do Codex.

**O app atualiza sozinho?**

Não. Ele consulta no máximo uma vez por dia se há versão nova, só lendo o número, e avisa. Você baixa e instala pela página da versão. Dá para desligar em Configurações.

**O app escreve nas pastas do Claude Code ou do Codex?**

Não. Ele só lê as sessões, linha por linha. A única exceção são os hooks de pareamento e de atenção, que você instala de propósito com `--instalar-hook`, com backup do arquivo original.

**O custo mostrado é o que eu paguei?**

Não. É uma estimativa pelo preço público da API de cada modelo. Quem usa plano de assinatura paga outro valor. Modelo sem preço aparece sem custo, nunca como zero.

**Como mudo o preço de um modelo?**

Edite o `precos.json` na pasta de dados do app (Configurações, em Sobre, mostra onde fica). O valor do arquivo vale mais que a tabela embutida.

**Um agente não aparece na lista.**

O app lê o Claude Code e o Codex. Sessões do Codex compactadas (`.jsonl.zst`) são lidas quando o comando `zstd` está instalado; sem ele, ficam de fora e o `--doctor` conta quantas são. Gemini e Cursor não estão entre os agentes lidos por enquanto.

**Por que um campo do prompt aparece em âmbar?**

Falta esse dado na sessão atual, por exemplo o branch. Preencha o campo no compositor ou escolha outra sessão em Trocar sessão. Enquanto houver campo vazio, Enviar ao terminal fica bloqueado.

**Onde ficam os prompts?**

Arquivos `.md`: os globais na pasta de dados do app e os do projeto em `.vulcan/prompts` dentro do projeto. Os caminhos exatos aparecem no diálogo Novo prompt.

**O que acontece quando fecho um terminal?**

A memória em Markdown dele, com comandos, tarefas, post-its, tags e a saída recente, é concluída. Ela aparece em Sessões recentes, na Visão geral, e no Índice.

**Removi um site por engano. Perdi a pasta?**

Não. Remover desregistra o site do Lerd e mantém a pasta. Mesmo quando você pede para apagar a pasta, ela vai para a Lixeira do sistema e pode ser restaurada.

**O que é o harness?**

É o contrato que os agentes seguem: itens com sensor, estado da execução e handoff. A aba Harness mostra em que item o trabalho está e o que está bloqueado.

**Instalar o harness mexe nos meus arquivos?**

Só com a sua confirmação, e depois de mostrar a lista exata. Arquivo existente nunca é sobrescrito; em `CLAUDE.md` ou `AGENTS.md` entra só um bloco marcado, que pode ser trocado depois.

**Como vejo a tela de abertura de novo?**

Clique em Início na barra lateral. Para ela voltar a abrir junto com o app, ligue em Configurações, ou desmarque a caixa na própria tela.

**Abri pelo navegador e pede token.**

A interface precisa do token que o app nativo cria a cada execução. Abra pelo Vulcan Celox, no atalho da Mesa ou em Aplicativos.

**O prompt enviado ao terminal já executa?**

Não. O texto entra no campo do agente como colagem e nada é enviado sozinho. Você revisa no terminal e aperta Enter.

**Como escondo itens da barra lateral?**

Em Configurações, desmarque o que não usa. Nada é apagado: o item some da barra, continua na busca (⌘K), e Mostrar tudo traz de volta.

**Onde mudo o tema e o idioma?**

Em Configurações, na seção Aparência, ou pela busca ⌘K. Escolha Português (Brasil), English (US) ou Español (España). Os menus do macOS também acompanham a mudança, sem fechar os terminais.

**Onde cadastro a chave da Anthropic?**

Em Configurações. Ela só é necessária para gerar documentação com IA; o resto do app funciona sem ela.

**Como vejo um arquivo que o agente não tocou?**

Abra a tela **Código**: ela mostra a árvore inteira da pasta. A aba Código da sessão mostra só o que aquela sessão tocou.

**Por que aparece Mudança no disco em vez do agente?**

O app só diz o nome do agente quando a sessão daquela pasta registrou a mesma edição em até 60 s. Formatador, gerador, `npm install` e outro editor não têm esse registro. O registro do agente também pode chegar um pouco depois da escrita: aí a marca muda sozinha.

**As marcas de Git da tela Código rodam git status?**

Não. `git status` e `git diff` no arquivo de trabalho executam programas definidos no próprio repositório, e o repositório pode ser de terceiros. As marcas M, U e D vêm do índice do Git comparado com o disco, sem ler conteúdo. Por isso um arquivo só tocado aparece como alterado. **Diff contra o Git** lê o último commit sem passar por esses programas.
