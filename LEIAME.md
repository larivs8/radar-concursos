# Instalação (grátis)
1. Crie um repositório no GitHub e envie todos os arquivos, inclusive a pasta oculta `.github`.
2. Telegram: fale com @BotFather, use /newbot e copie o token. Envie uma mensagem ao seu bot e abra https://api.telegram.org/botSEU_TOKEN/getUpdates para ver o chat id.
3. Settings > Secrets and variables > Actions: crie TELEGRAM_TOKEN e TELEGRAM_CHAT_ID. Para e-mail (Gmail): EMAIL_USER e EMAIL_PASS (senha de app).
4. Settings > Pages: "Deploy from a branch", main, / (root). No plano gratuito o repositório precisa ser público.
5. Actions > Monitorar concursos > Run workflow.

## Limites
- A fonte é o Google Notícias, não os Diários Oficiais. Confirme cada alerta no ato oficial.
- Fase e órgão são identificados pelo título da notícia; pode haver falhas ou alertas indevidos.
- O salário e a exigência de formação não são extraídos das notícias. Ajuste SALARIO em monitor.py e confira "qualquer área" no edital anterior ou na lei da carreira.
