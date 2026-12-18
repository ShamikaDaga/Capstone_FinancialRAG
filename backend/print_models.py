import os
from groq import Groq

def main():
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        print("GROQ_API_KEY is not set.")
        return
        
    client = Groq()
    try:
        models = client.models.list()
        print("Available Groq Models:")
        for m in models.data:
            print(f"- {m.id}")
    except Exception as e:
        print(f"Error fetching models: {e}")

if __name__ == "__main__":
    main()
