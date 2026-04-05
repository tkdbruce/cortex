import json
import os

def extract_claims(text, model="deepseek/deepseek-chat"):
    """Extract factual claims from text using LLM."""
    from cortex_tools.utils import call_openrouter
    
    messages = [
        {"role": "system", "content": "Extract all factual claims from the given text. Return as a JSON array of strings. Only include verifiable factual claims, not opinions or speculation."},
        {"role": "user", "content": f"Extract factual claims:\n\n{text}"}
    ]
    
    response = call_openrouter(messages, model=model, temperature=0.3)
    try:
        content = response["choices"][0]["message"]["content"]
        claims = json.loads(content)
        return json.dumps({"claims": claims, "count": len(claims)})
    except Exception as e:
        return json.dumps({"error": str(e), "raw_response": response})

def verify_claim(claim, model="deepseek/deepseek-chat"):
    """Verify a single claim using LLM reasoning."""
    from cortex_tools.utils import call_openrouter
    
    messages = [
        {"role": "system", "content": "You are a fact-checker. Analyze the given claim and determine its veracity. Return JSON with: verdict (true/false/unverifiable), confidence (0-100), reasoning, and suggested sources."},
        {"role": "user", "content": f"Fact-check this claim:\n\n{claim}"}
    ]
    
    response = call_openrouter(messages, model=model, temperature=0.2)
    try:
        content = response["choices"][0]["message"]["content"]
        return json.dumps(json.loads(content), indent=2)
    except Exception as e:
        return json.dumps({"error": str(e), "raw_response": response})

def fact_check_batch(claims, model="deepseek/deepseek-chat"):
    """Fact-check multiple claims in sequence."""
    results = []
    for claim in claims:
        result = verify_claim(claim, model)
        results.append(json.loads(result))
    return json.dumps(results, indent=2)

if __name__ == "__main__":
    print("Fact checker loaded")
