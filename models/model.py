import google.genai as genai
from google.genai import types
from PIL import Image
import os
from dotenv import load_dotenv
load_dotenv()

class GeminiModel:
    def __init__(self):
        # Configure the API key securely from environment variables
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise ValueError("GEMINI_API_KEY environment variable is not set.")
        
        genai.configure(api_key=api_key)
        self.model = genai.GenerativeModel('gemini-2.5-flash')

    def generate_text(self, prompt_text):
        """
        Sends a prompt to the Gemini model and returns the generated text.
        """
        try:
            # Generate content from the model
            response = self.model.generate_content(prompt_text)
            
            # Return the text from the response
            return response.text
            
        except Exception as e:
            return f"An error occurred while generating content: {e}"
        
    def generate_text_from_image(self, prompt: str, image_path: str) -> str:
        """Sends an image file and a text prompt to the Gemini Vision model."""
        
        # 1. Create the image part from the file path
        # Assuming the image is saved as PNG, adjust mime_type if needed
        try:
            image_part = types.Part.from_uri(uri=image_path, mime_type='image/png')
        except Exception as e:
            raise FileNotFoundError(f"Failed to load image file {image_path}: {e}")

        # 2. Define the content array (prompt + image)
        content = [prompt, image_part]
        
        # 3. Call the Vision model
        # 'gemini-2.5-flash' is multimodal and great for this task
        response = self.client.models.generate_content(
            model='gemini-2.5-flash', 
            contents=content
        )
        
        return response.text

# Example of how to use this class:
if __name__ == '__main__':
    gemini_ai = GeminiModel()
    test_prompt = "Write a short, engaging story about a robot who discovers an old record player."
    response = gemini_ai.generate_text(test_prompt)
    print(response)