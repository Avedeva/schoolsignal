# Deployment readiness

## Local launch

```powershell
python -m pip install -r requirements.txt
python -m pytest -q
streamlit run app.py
```

The bundled run is synthetic and offline. For a real run, provide data from an
authorised export or compliant provider and leave offline embeddings disabled.
The app does not scrape LinkedIn, log in to LinkedIn, or fetch a pasted URL.

## Streamlit Community Cloud

The repository is ready to connect to Streamlit Community Cloud:

1. Sign in with an authorised GitHub/Streamlit account.
2. Select `Avedeva/schoolsignal` and the `main` branch.
3. Set the entrypoint to `app.py` and deploy.
4. Do not add secrets unless an authorised provider adapter is added later.

This last step requires a human account connection and is intentionally not
automated. It does not require a payment or billing action. The app is useful
without a live LinkedIn provider because the synthetic fixture and authorised
upload/manual lanes are self-contained.

## Verification before publishing

```powershell
ruff check .
python -m pytest -q
python -m compileall -q src tests app.py cli.py
python cli.py --help
```

The SQLite database under `data/` and generated exports are local artifacts and
are ignored by Git. Keep provider credentials, personal data, and downloaded
model caches out of the repository.
