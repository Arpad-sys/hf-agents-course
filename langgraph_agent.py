import os
from dotenv import load_dotenv
from langchain_core.messages import HumanMessage
from langchain_core.tools import tool
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.graph import MessagesState, START, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

# 1. Környezeti változók betöltése (.env)
load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")
if not api_key:
    raise RuntimeError("Hiányzik a GEMINI_API_KEY a .env fájlból vagy a környezetből.")

# 2. Natív Google Gemini modell (ingyenes Google AI Studio végpont)
llm = ChatGoogleGenerativeAI(
    model="gemini-flash-lite-latest",
    google_api_key=api_key,
    temperature=0,
)


# 3. Hálózati eszköz definiálása (@tool)
@tool
def get_port_service(port: int) -> str:
    """Visszaadja a leggyakoribb hálózati szolgáltatást egy adott TCP portszámhoz.

    Args:
        port: A vizsgálandó TCP portszám (pl. 22, 53, 80, 443).
    """
    try:
        port_num = int(port)
    except (TypeError, ValueError):
        return f"Érvénytelen portszám: {port!r}. Egész számot adj meg (pl. 22, 80, 443)."

    services = {
        22: "SSH (Secure Shell - titkosított távoli elérés)",
        53: "DNS (Domain Name System - névfeloldás)",
        80: "HTTP (titkosítatlan webes forgalom)",
        443: "HTTPS (TLS-sel titkosított webes forgalom)",
    }
    return services.get(port_num, f"A {port_num}-es port nincs az alapértelmezett listában.")


tools = [get_port_service]
llm_with_tools = llm.bind_tools(tools)


# 4. Gráf csomópont (Node) definiálása
def assistant_node(state: MessagesState):
    response = llm_with_tools.invoke(state["messages"])
    return {"messages": [response]}


# 5. Állapotgép (StateGraph) összeállítása és fordítása
builder = StateGraph(MessagesState)
builder.add_node("assistant", assistant_node)
builder.add_node("tools", ToolNode(tools))

builder.add_edge(START, "assistant")
builder.add_conditional_edges("assistant", tools_condition)
builder.add_edge("tools", "assistant")

graph = builder.compile()

if __name__ == "__main__":
    print("--- LangGraph StateGraph ágens indítása ---")
    try:
        # stream_mode="updates" élőben mutatja, melyik csomópont (assistant / tools) dolgozik éppen
        for step in graph.stream(
            {"messages": [HumanMessage(content="Milyen szolgáltatás fut a 22-es és a 443-as TCP porton?")]},
            config={"recursion_limit": 8},
            stream_mode="updates",
        ):
            for node_name, node_output in step.items():
                last_msg = node_output["messages"][-1]
                print(f"\n[Csomópont: {node_name}]")
                if getattr(last_msg, "tool_calls", None):
                    print("  -> Eszközhívások:", last_msg.tool_calls)
                else:
                    print("  -> Tartalom:", last_msg.content)
    except Exception as exc:
        print(f"\nHiba történt a LangGraph futása közben: {exc}")