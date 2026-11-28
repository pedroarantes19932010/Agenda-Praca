# Implantação de piloto restrito — Render

A opção Free é destinada a demonstração e testes, não a serviço público com garantia de disponibilidade. Não crie um banco Render: o projeto já usa Supabase PostgreSQL. Não habilite serviços pagos sem aprovação.

1. Crie uma conta Render e conceda acesso apenas ao repositório privado Agenda-Praca. Crie um Web Service com runtime Python e branch main. Desative auto-deploy inicialmente.
2. Escolha a instância Free. Selecione a região disponível próxima ao banco de Ohio, considerando disponibilidade e transferência internacional.
3. Build Command: pip install -r requirements.txt
4. Start Command: uvicorn main:app --host 0.0.0.0 --port $PORT --workers 1
5. Health Check Path: /healthz
6. Em Environment, configure APP_ENV=production, COOKIE_SECURE=1 e DATABASE_URL com o usuário agenda_app do session pooler, senha codificada para URI e sslmode=verify-full. Nunca use postgres nem publique a URI.
7. Adicione um Secret File chamado supabase-ca.crt com o conteúdo exato do certificado CA baixado do Supabase. Configure PGSSLROOTCERT=/etc/secrets/supabase-ca.crt.
8. Configure PILOT_ACCESS_PASSWORD com uma senha aleatória independente (gere localmente com python -c "import secrets; print(secrets.token_urlsafe(32))"). Não reutilize credenciais. O usuário do acesso HTTP Basic é piloto. O acesso ao site exige esta senha e, separadamente, o login da aplicação para administração.
9. Confirme que HTTPS está ativo e que HTTP redireciona para HTTPS antes de digitar credenciais. Verifique que / e /api/activities retornam 401 sem autenticação de piloto, que /healthz funciona sem revelar dados e que as sete atividades e o login administrativo funcionam após autenticação.
10. Verifique a origem dos IPs observados pela aplicação e a configuração de proxies confiáveis antes de abrir cadastro. Não confie indiscriminadamente em X-Forwarded-For.

Não compartilhe o link e a senha do piloto com o público nem use dados reais de moradores. O acesso restrito é temporário e não substitui autenticação individual, LGPD, proteção distribuída, revisão de imagens/contatos e testes de recuperação. O plano gratuito pode suspender o serviço após inatividade e possui limites de uso. O backup deve permanecer fora do filesystem efêmero da hospedagem.

Documentação oficial: https://render.com/docs/deploy-fastapi ; https://render.com/docs/free ; https://render.com/docs/configure-environment-variables .
