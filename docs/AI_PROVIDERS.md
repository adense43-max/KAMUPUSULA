# KamuPusula AI providers

The backend supports free-tier Gemini and Groq API access with server-side
provider failover. Default order: Gemini, then Groq. The existing OpenAI
provider is opt-in only.

## Render API service environment variables

Set these on the **KamuPusula API web service**, not on the static website:

- `GEMINI_API_KEY`: key created in Google AI Studio.
- `GROQ_API_KEY`: key created in Groq Console.
- `GEMINI_MODEL`: optional; defaults to `gemini-3.8-flash`.
- `GROQ_MODEL`: optional; defaults to `openai/gpt-oss-120b`.
- `KAMUPUSULA_AI_PROVIDER_ORDER`: optional; defaults to `gemini,groq`. Set it to `gemini,groq,openai` only if you explicitly want OpenAI as a final fallback.

The service tries the first configured provider. If it is unavailable, rate
limited, or returns an unusable response, the next configured provider is tried.
The default never calls OpenAI, even if an old OpenAI key remains configured.
OpenAI is called only when you explicitly add it to
`KAMUPUSULA_AI_PROVIDER_ORDER`.

## Free quota and data notes

Free tiers are subject to provider/model-specific rate and daily token limits.
A quota error automatically moves to the next configured provider; if all
providers are unavailable, the summary remains absent and the existing
rule-based extraction continues. The application never upgrades a provider
plan or incurs a charge automatically.

Only public recruitment-notice content should be sent to these providers.
Do not include applicant profiles, private user data, credentials, or secrets
in model prompts. Google AI Studio's free tier may use submitted content to
improve Google products; review the current provider terms before enabling it
for sensitive content.

API keys must be stored as encrypted Render environment variables. Never put
them in source code, client-side JavaScript, GitHub commits, or chat messages.
