# Agenda da Praça — Praça Edmundo Bittencourt

Site comunitário da Praça Edmundo Bittencourt, conhecida como Praça do Bairro Peixoto, em Copacabana, Rio de Janeiro. A agenda reúne sete atividades, mapa, formulário de sugestões, contas de moradores, mural e comentários moderados.

## Hospedagem e dados

A publicação usa um Cloudflare Worker gerenciado pelo Sites e banco persistente Cloudflare D1, declarado em `.openai/hosting.json` como `DB`. A migração SQL inicial está em `drizzle/0000_agenda_praca_schema.sql`; o conjunto inicial fica em `data-seed.json` e é gravado uma vez no D1 pela primeira carga do site. A inserção é idempotente e não substitui edições administrativas já salvas.

A gestão acessa o painel com a conta ChatGPT proprietária do Site. Moradores criam contas locais; senhas são armazenadas com PBKDF2 e os cookies de sessão são `HttpOnly`, `Secure` e `SameSite=Strict`. Sugestões, comentários e publicações ficam pendentes até aprovação. O formulário registra pedidos no painel; não envia e-mail automaticamente.

## Dados da agenda

Os horários e contatos foram informados para o projeto e ainda precisam ser conferidos com seus responsáveis. O nome oficial e o nome popular da praça aparecem juntos no cabeçalho. O ponto exato de algumas atividades permanece marcado para confirmação. Os arquivos de BI com valores de exemplo são demonstrações; indicadores reais devem ser exportados pelo painel depois que houver inscrições reais.

A agenda inicial inclui:

- Pintura infantil: Juliana Alencar, sábado, 10h–12h.
- Adestramento: terça, quinta e sábado, 16h–17h.
- Futsal: Thiago Viana, segunda, quarta e sexta-feira, 14h–16h.
- Tai Chi: terça e quinta-feira, 9h–10h.
- Funcional: segunda e quinta-feira, 14h–15h.
- Musculação ao ar livre: segunda e quinta-feira, 15h–16h.
- Feira: quarta-feira, 9h–17h.

Esses horários são cadastros iniciais para a agenda e precisam de validação dos responsáveis antes de serem tratados como confirmação pública.

## Construir e verificar

Requer Node.js 22 ou superior. Execute:

```bash
bash scripts/build.sh
node scripts/validate-artifact.mjs
```

`dist/server/index.js` é gerado pelo build e não deve ser editado diretamente. As imagens são incorporadas no Worker para publicação como um único artefato.

## Privacidade

O banco armazena contas e solicitações para administrar a agenda. Contatos de sugestões ficam visíveis apenas à gestão; comentários e avisos são exibidos após moderação. Antes de usar o site para inscrições reais, revise as autorizações de divulgação, a política de privacidade, as permissões de fotos e a confirmação dos dados com a Associação Oásis e os responsáveis pelas atividades.
