
from pydantic import BaseModel, Field

class PredictionRequest(BaseModel):
    """
    Pydantic request schema for input telemetry metrics validation.
    """
    cpu_usage: float = Field(
        ..., 
        ge=0.0, 
        description="CPU utilization percentage or decimal value",
        json_schema_extra={"example": 92.5}
    )
    memory_usage: float = Field(
        ..., 
        ge=0.0, 
        description="Memory utilization percentage or decimal value",
        json_schema_extra={"example": 84.2}
    )
    latency_ms: float = Field(
        ..., 
        ge=0.0, 
        description="HTTP request latency in milliseconds",
        json_schema_extra={"example": 410.0}
    )
    error_rate: float = Field(
        ..., 
        ge=0.0, 
        description="Error rate ratio or percentage",
        json_schema_extra={"example": 0.08}
    )


class PredictionResponse(BaseModel):
    """
    Pydantic response schema for anomaly detection inference results.
    """
    prediction: str = Field(..., description="'anomaly' or 'normal'")
    is_anomaly: bool = Field(..., description="True if anomalous, False otherwise")
    anomaly_score: float = Field(..., description="Anomaly score output from model decision_function")
