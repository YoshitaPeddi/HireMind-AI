from questions import QUESTIONS

def ask_question(question):
    print(question)
    answer = input("Your answer (Enter to skip): ").strip()
    return answer


def run_interview():
    print("HireMind AI | Python practice")
    answers = []

    for question in QUESTIONS:
        answer = ask_question(question)
        answers.append(answer)

    print("\nInterview review")
    answered = 0
    for question, answer in zip(QUESTIONS, answers):
        print(question)
        if answer:
            print("You said:", answer)
            answered += 1
        else:
            print("Skipped")

    print(f"Answered {answered} of {len(QUESTIONS)} questions.")


if __name__ == "__main__":
    run_interview()
