import sys

from google.genai import errors

from gemini_client import client


def list_models_supporting_action(supported_action_name):
    try:
        return sorted(
            model.name
            for model in client.models.list()
            if supported_action_name in (model.supported_actions or [])
        )
    except errors.APIError as api_error:
        raise RuntimeError(f"Could not list models (HTTP {api_error.code}): {api_error.message}") from api_error


def list_models_that_support_generate_content():
    return list_models_supporting_action("generateContent")


if __name__ == "__main__":
    requested_action_name = sys.argv[1] if len(sys.argv) > 1 else "generateContent"
    try:
        for available_model_name in list_models_supporting_action(requested_action_name):
            print(available_model_name)
    except RuntimeError as readable_error:
        print(readable_error)
