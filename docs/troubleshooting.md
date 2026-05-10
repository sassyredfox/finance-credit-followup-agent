# Troubleshooting

## LLM Errors
- Ensure the correct API key is set in `.env`.
- Confirm the provider selected matches the key provided.
- Check the `DEFAULT_LLM_PROVIDER` value in `.env`.

## Email Delivery Failures
- Check SMTP credentials and port.
- Verify the allowed sender domain setting.
- Use Dry Run mode to test without sending.
- Ensure SPF/DKIM are aligned for the sender domain.

## Validation Failures
- Review prompt templates for the stage.
- Inspect generated email content in the preview page.
- Confirm the CTA and payment link appear in the body.

## Missing Data
- Ensure all required fields exist in the upload file.
- Use the sample data format as a reference.

## Audit Logs Not Updating
- Confirm `database/logs.db` is writable
- Check `logs/` directory permissions
- Review application logs in `logs/app.log`
