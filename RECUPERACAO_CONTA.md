# Recuperação de conta (operador autorizado)

O utilitário recover_account.py redefine a senha de uma conta local existente e revoga suas sessões em uma transação. Não concede privilégios administrativos, não cria usuários e não é uma rota pública.

1. Verifique a identidade do titular por um procedimento independente e autorizado. Não redefina senhas apenas porque alguém conhece o e-mail cadastrado.
2. Pare todos os processos da aplicação (inclusive a hospedagem) para evitar concorrência com logins em andamento.
3. Em uma sessão administrativa local, configure explicitamente DATABASE_URL para o banco desejado, usando TLS verify-full e o certificado confiável quando remoto. Use o usuário administrativo do banco apenas para essa manutenção; a conta agenda_app não tem permissão de UPDATE em users. Não utilize APP_ENV=production neste terminal de manutenção. Não coloque credenciais no histórico nem em arquivos versionados.
4. Execute python recover_account.py --confirm-maintenance, confira o banco exibido, informe o e-mail verificado e uma nova senha de 16 a 128 caracteres nos prompts.
5. Encerre o terminal administrativo, reinicie o serviço com agenda_app e verifique o acesso. Não envie senhas por canais inseguros.

Para recuperar contas Supabase Auth, use o procedimento do provedor, não este utilitário.

A recuperação manual é um procedimento restrito para o piloto. Não equivale a recuperação autônoma por e-mail, confirmação de identidade ou autenticação multifator. Antes de abrir cadastro geral, implemente um fluxo seguro de confirmação e recuperação, com comunicação ao titular e auditoria de manutenção sem registrar senhas.
