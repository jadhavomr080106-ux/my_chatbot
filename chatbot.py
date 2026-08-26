from openai import OpenAI

client = OpenAI()

VECTOR_STORE_ID = "vs_6a8eab6abcac8191aa16be79fa849c78"

previous_response_id = None

print("Study Chatbot started!")
print("Your Digital Communication PDF is connected.")
print("Commands:")
print("  /quiz    - Generate a quiz from the PDF")
print("  /summary - Summarize the PDF")
print("  bye      - Exit")
print()

while True:
    message = input("You: ").strip()

    if message.lower() == "bye":
        print("Bot: Goodbye!")
        break

    # Special command: /quiz
    if message.lower() == "/quiz":
        prompt = (
            "Create a study quiz using ONLY information from the connected "
            "Digital Communication PDF. Give 10 questions. Mix conceptual "
            "and numerical/application-style questions when the PDF supports "
            "them. Do not give the answers immediately. Number the questions."
        )

    # Special command: /summary
    elif message.lower() == "/summary":
        prompt = (
            "Summarize the connected Digital Communication PDF using ONLY "
            "information from the document. Organize the summary by the main "
            "topics covered in the document. Keep important definitions, "
            "formulas, conditions, and key points. Use simple language."
        )

    # Normal question
    else:
        prompt = message

    if previous_response_id is None:
        response = client.responses.create(
            model="gpt-5.4-mini",
            input=prompt,
            tools=[
                {
                    "type": "file_search",
                    "vector_store_ids": [VECTOR_STORE_ID]
                }
            ]
        )
    else:
        response = client.responses.create(
            model="gpt-5.4-mini",
            previous_response_id=previous_response_id,
            input=prompt,
            tools=[
                {
                    "type": "file_search",
                    "vector_store_ids": [VECTOR_STORE_ID]
                }
            ]
        )

    answer = response.output_text

    print("\nBot:", answer)
    print()

    previous_response_id = response.id