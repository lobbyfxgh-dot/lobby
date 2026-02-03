import random

def generate_question():
    a = random.randint(1, 20)
    b = random.randint(1, 20)
    op = random.choice(["+", "-", "*"])

    question = f"{a} {op} {b}"
    answer = eval(question)

    return {
        "question": question,
        "answer": answer
    }
