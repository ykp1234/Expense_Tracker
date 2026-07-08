# Deploying to Streamlit Community Cloud (free)

> **Can I run Ollama on Streamlit Cloud?** No. Free Streamlit Cloud containers have
> ~1 GB RAM, no GPU, and don't allow background services — a local LLM won't run there.
> The chatbot automatically uses your **Groq API key** instead (free tier, open-source
> Llama models). Locally, it still prefers Ollama if it's running.

## Steps

1. Push this folder to a **private** GitHub repository
   (`.gitignore` already keeps your `secrets.toml` out of the repo).
2. Go to https://share.streamlit.io → **New app** → pick the repo, branch `main`,
   main file `app.py`.
3. In the app's **Settings → Secrets**, paste:

   ```toml
   GROQ_API_KEY = "your-groq-key-here"
   ```

4. Deploy. The upload sidebar works as-is — users upload their own statements each
   session; nothing is stored on the server between sessions.

## Important notes

- **Don't commit `.streamlit/secrets.toml`** (the provided `.gitignore` handles this).
- Anyone with the app URL can use it. Keep the URL private, or add
  [st.login / password gating](https://docs.streamlit.io) if you share it.
- Never bake your own bank data into the deployed app — upload per session instead.
- If your Groq key ever leaks (e.g. pasted in a public chat/repo), revoke it at
  console.groq.com and create a new one.
