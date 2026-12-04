"""Sample application demonstrating LLM cost risks detected by tokenwise."""

SYSTEM_PROMPT = """
You are an expert enterprise assistant. Always follow every single formatting rule carefully.
""" + ("Please verify all constraints and double check your work. " * 60)


def classify_ticket(client, ticket_text: str) -> str:
    # Expensive frontier model used for simple classification without max_tokens!
    resp = client.chat.completions.create(
        model="gpt-4",
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": ticket_text},
        ],
    )
    return resp.choices[0].message.content


def summarize_doc(client, doc: str) -> str:
    # Another high-cost model call
    resp = client.messages.create(
        model="claude-3-5-sonnet-20241022",
        messages=[{"role": "user", "content": doc}],
    )
    return resp.content[0].text
