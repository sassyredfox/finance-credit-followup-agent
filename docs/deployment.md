# Deployment Guide

## Local Demo
- Use Streamlit locally for demos and portfolio showcases.
- Ensure `.env` is configured before launching.
 - Run tests with `pytest` before live demos.

## Streamlit Cloud
- Add secrets via Streamlit Cloud secrets manager.
- Store API keys and SMTP credentials securely.
 - Set `DEFAULT_LLM_PROVIDER` in secrets to control provider selection.

## Container Deployment
- Package the project with a Dockerfile (optional).
- Mount `.env` as a secret at runtime.

## Production Checklist
- Disable Dry Run mode only after SMTP verification
- Confirm sender domain validation is configured
- Confirm database and logs directories are writable
- Rotate demo credentials after every showcase
