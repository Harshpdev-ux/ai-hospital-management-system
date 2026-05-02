def predict_disease(symptoms):

    symptoms = [s.strip().lower() for s in symptoms]

    if "fever" in symptoms:
        return "Flu"

    elif "skin rash" in symptoms:
        return "Skin Infection"

    elif "chest pain" in symptoms:
        return "Heart Problem"

    elif "joint pain" in symptoms:
        return "Arthritis"

    else:
        return "General"


def suggest_doctor(disease):

    mapping = {
        "Flu": "General Physician",
        "Skin Infection": "Dermatologist",
        "Heart Problem": "Cardiologist",
        "Arthritis": "Orthopedic",
        "General": "General Physician"
    }

    return mapping.get(disease, "General Physician")


def suggest_test(disease):
    tests = {
        "flu": "Blood Test",
        "heart issue": "ECG",
        "migraine": "Brain Scan"
    }
    return tests.get(disease, "General Checkup")