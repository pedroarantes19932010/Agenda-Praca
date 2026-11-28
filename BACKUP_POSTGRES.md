# Backup PostgreSQL da Agenda da Praça

O script backup_postgres.py cria uma cópia lógica local das quatro tabelas da aplicação. Não é uma cópia de todo o projeto Supabase, nem de Auth, Storage, funções, papéis, permissões ou configurações. A versão atual da aplicação usa autenticação própria.

## Windows

Instale as ferramentas oficiais PostgreSQL (pg_dump e pg_restore), com versão principal compatível com o servidor. Confirme que estão no PATH. Use certificado CA do projeto, sessão pooler e a conta administrativa exclusivamente para backup; a senha é solicitada pelo pg_dump, sem colocá-la no comando.

Exemplo PowerShell, a partir da pasta do projeto:

```powershell
.\.venv\Scripts\python.exe backup_postgres.py --host SEU-HOST-POOLER --user postgres.SEU-PROJETO --certificate "$env:USERPROFILE\Downloads\supabase-ca.crt"
```

O diretório backups é ignorado pelo Git. A cópia contém dados pessoais, hashes e sessões: não compartilhe, mantenha em volume criptografado e com acesso restrito. O TLS protege o transporte, não criptografa o arquivo salvo. Defina retenção e descarte seguros.

O script confirma que pg_restore consegue ler o índice do arquivo. Isso não comprova restauração integral. Antes de usar em produção, execute um backup real e restaure em um PostgreSQL isolado sem dados de moradores, com roles necessárias preparadas; valide esquema, contagens, sequências e políticas RLS. Não execute restore sobre o banco em uso; reconfigure permissões e invalide sessões restauradas antes de qualquer uso. O teste automatizado simula as ferramentas, não acessa o banco.

A frequência de backup e a cópia externa criptografada precisam ser definidas pelo operador. Nenhum backup remoto ou agendamento é criado por este script.
