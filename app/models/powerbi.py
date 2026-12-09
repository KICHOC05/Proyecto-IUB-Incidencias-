"""Esquema publico para configurar el iframe Secure Embed de Power BI."""
from pydantic import BaseModel, ConfigDict


class PowerBiEmbedConfig(BaseModel):
    """Datos del informe; no incluye tokens, secretos ni credenciales."""

    model_config = ConfigDict(frozen=True)

    report_id: str
    workspace_id: str
    tenant_id: str
    embed_url: str
