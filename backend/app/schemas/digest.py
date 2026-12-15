from pydantic import BaseModel, ConfigDict


class DigestPreferenceUpdate(BaseModel):
    email_digest_enabled: bool


class DigestPreferenceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    email_digest_enabled: bool
