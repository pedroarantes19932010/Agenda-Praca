# Agenda da Praça — Bairro Peixoto | versão 22

Projeto de extensão de Engenharia de Software, evoluído da versão 20 para uma aplicação web com persistência de dados. O design, as sete atividades, fotos e contatos originais foram preservados como base. O estado das parcerias é informado pela organização, não verificado independentemente.

## Início rápido (Windows)

Extraia todo o ZIP e abra a pasta `praca-v22`. Clique duas vezes em `iniciar-windows.bat` (ou execute `.\iniciar-windows.bat` no PowerShell). O script cria o ambiente virtual, instala dependências e inicia o servidor. É necessário Python 3.10 ou superior; recomendamos 3.12. Na primeira instalação, é necessária conexão à internet. Mantenha a janela aberta e acesse http://127.0.0.1:8000 quando aparecer `Application startup complete`. Para confirmar a conexão e o banco, abra http://127.0.0.1:8000/api/health. Se falhar, copie a mensagem de erro. Se a porta 8000 estiver ocupada, siga os comandos manuais com `--port 8001` e abra http://127.0.0.1:8001.

Para criar ou promover sua conta administrativa local, use `criar-admin-windows.bat` em uma segunda janela. Digite seu e-mail e, se a conta não existir, uma senha de no mínimo 10 caracteres (não será exibida). Para fazer backup SQLite, use `backup-windows.bat`; os arquivos da pasta `backups` contêm dados pessoais e não devem ser enviados ao GitHub. Não substitua um banco existente ao atualizar. A versão 22 preserva a estrutura da versão 21; caso você já tenha cadastrado dados no banco local anterior, pare o servidor e copie o arquivo `agenda.db` para a nova pasta, guardando uma cópia de segurança. O banco não está incluído no ZIP.

## Executar no Windows (PowerShell)

1. Extraia o ZIP. Abra a pasta `praca-v22` no VS Code e abra o terminal PowerShell.
2. Crie o ambiente e instale as dependências:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000
```

3. Abra http://127.0.0.1:8000 no navegador. **Não abra o index.html diretamente.** O servidor cria `agenda.db` e importa as sete atividades na primeira execução. Deixe o terminal aberto enquanto usa o sistema. Para parar, Ctrl+C.
4. Para habilitar seu próprio administrador, em outro terminal na mesma pasta:

```powershell
.\.venv\Scripts\python.exe admin.py seu-email@example.com --name "Administrador"
```

Substitua o endereço pelo seu e-mail real. Se a conta ainda não existir, escolha uma senha quando solicitado. Se existir, o comando a promove. Não compartilhe a senha, não publique o banco e não conceda permissões a e-mails não verificados. Para a Associação Oásis, use uma conta individual autorizada e repita o comando para o e-mail correspondente. Saia e entre novamente para atualizar a interface.

## O que está implementado

- Busca por nome, responsável, telefone e categoria, inclusive sem acentos; filtros e calendário semanal.
- Mapa incorporado do Google Maps e link de rota (requer internet); espaços descritos, sem inventar coordenadas de atividades.
- Cadastro e login locais com hash Argon2, cookies HttpOnly/SameSite e sessões com expiração; logout; papéis morador/administrador.
- Sugestões persistidas sem abrir e-mail; moderação administrativa.
- Inscrições de interesse com consentimento, acompanhamento individual e aprovação/recusa. Sem capacidade informada, não inventa quantidade de vagas. Capacidade pode ser cadastrada no painel. Aprovação controla vagas (transações com bloqueio de linha em PostgreSQL); a inscrição não é confirmação automática.
- Mural e comentários com revisão antes da publicação. O painel edita horários, nomes, localização, capacidade, status, contatos; adiciona ou inativa atividades; revisa sugestões, comentários, avisos e inscrições.
- Exportação CSV de indicadores agregados, sem nomes ou e-mails, para Power BI.
- Imagens externas ao HTML em WebP, carregamento sob demanda; código separado em HTML/CSS/JS, Python/FastAPI e SQLAlchemy.

## Arquitetura

`static/index.html`, `static/site.css`, `static/site.js`: interface responsiva. `main.py`: API e modelos de dados. `seed.json`: dados iniciais. `admin.py`: provisionamento controlado de administradores. `tests/`: teste integrado. `bi/`: modelo de relatório Power BI. `.github/workflows/tests.yml`: CI em pushes e PRs. A documentação da API é disponibilizada em `/docs`.

## PostgreSQL e Supabase Auth (opcionais, para implantação)

SQLite foi escolhido para permitir execução local sem conta em serviços externos. PostgreSQL usa os mesmos modelos SQLAlchemy; crie um banco vazio (por exemplo, em Supabase) e configure as variáveis no ambiente. Use uma conexão direta ou pool de sessão compatível, conforme o provedor. Nunca compartilhe a senha do banco.

```powershell
$env:DATABASE_URL = 'postgresql+psycopg://USUARIO:SENHA@HOST:5432/BANCO?sslmode=require'
```

Supabase Auth é uma integração opcional: o front-end chama as rotas de autenticação do Supabase e a API valida o token no endpoint `/auth/v1/user`, exige e-mail confirmado e emite uma sessão local. Configure um projeto com confirmação de e-mail ativada e URLs de redirecionamento do domínio autorizado. Use a chave pública anon (nunca service_role). Configure **antes** de cadastrar moradores, em um banco novo; não reutilize automaticamente contas locais de um banco anterior. Cadastre e confirme a conta do administrador no Supabase, entre no site uma vez e só depois promova-a com `admin.py` no mesmo banco.

```powershell
$env:SUPABASE_URL = 'https://SEU-PROJETO.supabase.co'
$env:SUPABASE_ANON_KEY = 'SUA-CHAVE-PUBLICA'
```

Esses serviços precisam ser provisionados por quem possui a conta. A configuração PostgreSQL/Supabase não foi validada contra serviços reais; nenhum projeto externo foi criado. `COOKIE_SECURE=1` é obrigatório ao hospedar com HTTPS, mas deve ficar desligado no HTTP local. A `.env.example` documenta variáveis; o código lê o ambiente, não carrega o arquivo `.env` automaticamente.

## Testes

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

O teste integrado passa pelo cadastro, login, autorização administrativa, comentários, mural, sugestões, inscrição duplicada, moderação, vagas, exportação e logout usando um banco isolado temporário. O JavaScript passa pela validação de sintaxe do Node. A tentativa de teste visual no navegador foi bloqueada pela política do ambiente (localhost). Portanto, a interface ponta a ponta e o carregamento do mapa ainda devem ser validados no seu computador. A integração PostgreSQL e Supabase também exige testes próprios antes de publicar.

## GitHub e Power BI

Crie um repositório (preferencialmente privado até revisar os dados e as imagens). A pasta já inclui `.gitignore` e CI. Não publique credenciais, banco de dados, contatos particulares sem autorização ou imagens sem direitos de uso. Não foi criado repositório externo. Consulte `bi/README.md` para importar o CSV e construir os visuais no Power BI Desktop. Não há arquivo `.pbix` pronto: ele depende do aplicativo Power BI.

## Checklist antes da produção

- Confirmar os responsáveis, horários, parcerias e autorização para divulgação de contatos e fotos. A feira retratada na foto substituta é de referência, não uma prova de localização.
- Configurar hospedagem, HTTPS, PostgreSQL, confirmação de e-mail, recuperação de senha, envio de e-mail transacional se desejado, monitoramento e backups.
- Revisar LGPD (aviso de privacidade, retenção, exclusão e acesso aos dados), regras do mural, direitos de imagem e uso de dados de menores. Inscrições devem ser feitas por adultos responsáveis.
- Implementar proteção contra abuso, limitação de requisições, recuperação de conta, encerramento de sessões e auditoria de ações administrativas antes de exposição pública. Revisar segurança e testar a concorrência de inscrições em PostgreSQL. Não use a versão de desenvolvimento diretamente na internet.
- Definir capacidades e pontos exatos com responsáveis. A API armazena a localização textual, não coordenadas não verificadas.
- As sugestões são vistas no painel, não enviadas por e-mail automaticamente. Contatos dos moradores ficam restritos à gestão; nome do autor é exibido quando a publicação é aprovada.

## Limites de requisições (proteção inicial contra abuso)

A API limita requisições POST por endereço IP: login e sessão externa (10/minuto por rota), cadastro (5/10 minutos), sugestões e mural (5/minuto por rota), comentários e inscrições (10/minuto por grupo de rotas). Exceder o limite retorna HTTP 429 com Retry-After. As consultas GET não são limitadas por este componente.

Os contadores ficam na memória de cada processo, não contêm senhas ou e-mails, são limitados a 10 mil chaves e são reiniciados com o servidor. Use inicialmente um único worker; para múltiplos workers ou instâncias, adote um limitador compartilhado e proteção de borda. Configure os proxies confiáveis do Uvicorn de acordo com a hospedagem, nunca aceite cabeçalhos encaminhados de clientes arbitrários. IPs compartilhados podem dividir os limites. Isso não impede ataques distribuídos nem substitui confirmação de e-mail, recuperação de conta, CAPTCHA quando necessário e monitoramento. Ajuste os limites após observar uso legítimo.

## Configuração de produção

Defina APP_ENV=production na hospedagem, COOKIE_SECURE=1, DATABASE_URL com PostgreSQL, usuário dedicado e sslmode=verify-full, e PGSSLROOTCERT com o caminho do certificado confiável fornecido pelo banco. Não coloque senhas no repositório. O modo de produção rejeita SQLite, o usuário postgres padrão, TLS sem verificação completa e cookies sem Secure. O modo local continua funcionando em HTTP sem APP_ENV=production. A documentação interativa da API é desativada em produção. A API inclui cabeçalhos contra incorporação em frames, MIME sniffing e cache de respostas, além de HSTS em produção. A hospedagem ainda deve fornecer HTTPS e redirecionar HTTP para HTTPS no proxy; configure apenas proxies confiáveis. A trava de configuração não verifica privilégios reais do usuário do banco nem substitui auditoria, revisão LGPD, backups e testes de implantação.
