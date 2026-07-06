from typing import Literal
from pydantic import BaseModel, Field
from stack_sentinel.agent.state import AgentState
from stack_sentinel.agent.routing import extract_ids, extract_service


class IntentResult(BaseModel):
    intent: Literal["ticket", "build", "docs", "incident", "unknown"] = Field(
        description="Categoria da pergunta do usuario."
    )


SYSTEM = (
    "Classifique a pergunta do usuario em UMA destas categorias: "
    "ticket, build, docs, incident, unknown. "
    "Use 'incident' quando a pergunta pede uma visao ampla de um incidente, "
    "envolvendo servico, build e politica ao mesmo tempo. "
    "Use 'unknown' se a pergunta estiver fora do dominio de suporte tecnico."
)


def classify_intent_node(state: AgentState, llm) -> dict:
    structured = llm.with_structured_output(IntentResult)
    result = structured.invoke([
        ("system", SYSTEM),
        ("user", state["user_input"]),
    ])
    ids = extract_ids(state["user_input"])
    service = extract_service(state["user_input"])
    return {"intent": result.intent, **ids, "service": service}
