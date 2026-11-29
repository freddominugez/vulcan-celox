# Testes

`bash scripts/validate.sh` é o sensor único: **o código de saída decide**.

## O que o validate.sh roda

| Passo | Confere |
|-------|---------|
| `compileall` | Sintaxe do Python |
| Comparação do manual | `docs/pt-BR/user-guide.md`, `docs/en/user-guide.md` e `docs/es/user-guide.md` iguais ao que o `scripts/manual_md.py` gera |
| `unittest` | Suíte inteira, no Python atual e no Python 3.9 do sistema |
| `--selftest` | Reserva em tkinter, também com Lerd falso e painel fora do ar |
| Build do bundle | `swiftc`, `plutil`, o ícone |
| Snapshot nativo | App real desenhando rotas em PNG |
| Telas com Lerd falso | Seletores começam como erro e só saem quando aparecem |
| Texto digitado sobrevive | Campos do compositor enquanto a lista de sites muda |
| Janela presa | A janela fica na origem do app |
| Pasta hostil | O servidor não importa módulo da pasta atual |
| Instalação | Instala em pastas temporárias |

Quando o `validate.sh` falha, antes de apagar a pasta temporária ele copia os `logs/` de cada `home-*`, o `lerd-api.err` e as capturas para `${VULCAN_VALIDATE_FALHA:-$TMPDIR/vulcan-validate-falha}`, imprime `logs preservados em <pasta>`, o fim do `servidor-erro.log` e os processos `vulcan_celox` que sobraram. A pasta é substituída a cada falha; com sucesso, nada fica. O código de saída não muda. No GitHub Actions, o job do macOS sobe essa pasta como artefato quando falha. Para conferir o caminho, `VULCAN_VALIDATE_FALHAR_APOS_SNAPSHOT=1` (só para teste) força uma falha logo depois do primeiro snapshot nativo.

`bash scripts/test_linux.sh` roda a suíte num contêiner `python:3.9-slim` (podman ou docker). O GitHub Actions também gera os pacotes de Linux, confere os hashes e instala o `.deb` no Ubuntu 22.04.

`bash scripts/sensores_linux.sh` abre a casca GTK do Linux numa janela WebKit2GTK de verdade pelo modo sensor oculto de `desktop_linux.py` (`--route`, `--size`, `--wait`, `--eval`, `--snapshot`, com as saídas 0, 1, 2 sem GTK, 3 erro de JavaScript e 4 fora da origem, como no macOS). Confere as rotas principais, um erro de JavaScript proposital, a tela Code, o foco no terminal destacado (N9), o compositor do Codex em 900x480 (N14) e o `SIGTERM` na janela GTK e no modo navegador. No GitHub Actions o job `gtk-sensors` roda o script no Ubuntu 24.04 sob `dbus-run-session -- xvfb-run`; numa área de trabalho Linux, basta `bash scripts/sensores_linux.sh`. Os ajudantes comuns aos dois sensores ficam em `scripts/sensores_comum.sh`.

## Princípios

- **O sensor decide, não quem escreveu.** Um item do contrato está pronto quando o sensor dele está verde.
- **Falha primeiro.** A correção começa por um teste que reproduz o defeito e falha.
- **Não enfraquecer teste.**
- **Fixtures reais.** `tests/fixtures/agents/` tem sessões reais anonimizadas do Claude Code e do Codex, e casos sintéticos marcados.
- **Nunca tocar no mundo real.** Os testes usam `VULCAN_CELOX_HOME`, `tests/tools/fake_lerd_api.py` e `tests/tools/fake-lerd`. Nunca leem o `~/.claude` nem o `~/.codex` reais e nunca tocam no Lerd real.
- **Vigiar o vigia.** Sensor que passa sem verificar nada é defeito. Os roteiros de snapshot levam uma marca que falha se o roteiro não rodou.

## Aceite de ponta a ponta

`tests/test_aceite_pareamento.py` percorre o caminho aba, sessão, prompt com PTY real, shell real e um executável `claude` falso que grava uma sessão. Não roda os agentes de verdade, porque gastaria cota e gravaria nas pastas reais.


## Escrever um teste

Use `unittest`, só biblioteca padrão. Para o que roda processo, use o `FakeRunner`. Para uma tela, acrescente uma rota com seletores ao `validate.sh`. Os testes de servidor em `tests/` usam uma classe base que sobe um servidor real numa porta livre, com pasta de dados temporária.
