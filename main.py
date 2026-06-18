from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List
import sys
from io import StringIO
import traceback
import os
from openai import OpenAI

app = FastAPI()

# Enable CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class CodeRequest(BaseModel):
    code: str

class CodeResponse(BaseModel):
    error: List[int]
    result: str

def execute_python_code(code: str) -> dict:
    old_stdout = sys.stdout
    sys.stdout = StringIO()
    
    try:
        exec(code)
        output = sys.stdout.getvalue()
        return {"success": True, "output": output}
    except Exception as e:
        output = traceback.format_exc()
        return {"success": False, "output": output}
    finally:
        sys.stdout = old_stdout

def analyze_error_with_ai(code: str, error_traceback: str) -> List[int]:
    client = OpenAI(
        api_key=os.environ.get("AIPIPE_TOKEN"),
        base_url="https://aipipe.org/openai/v1"
    )
    
    prompt = f"""Analyze this Python code and its error traceback.
Identify the line number(s) where the error occurred.

CODE:
{code}

TRACEBACK:
{error_traceback}

Return ONLY a JSON object with the line numbers where errors occurred.
Format: {{"error_lines": [line_number1, line_number2, ...]}}"""

    try:
        response = client.chat.completions.create(
            model="openai/gpt-4.1-nano",
            messages=[{"role": "user", "content": prompt}],
            temperature=0,
            response_format={"type": "json_object"}
        )
        
        import json
        result = json.loads(response.choices[0].message.content)
        return result.get("error_lines", [])
    except Exception as e:
        print(f"AI analysis error: {e}")
        return []

@app.post("/code-interpreter")
async def code_interpreter(request: CodeRequest):
    execution_result = execute_python_code(request.code)
    
    if execution_result["success"]:
        return CodeResponse(error=[], result=execution_result["output"])
    else:
        error_lines = analyze_error_with_ai(request.code, execution_result["output"])
        return CodeResponse(error=error_lines, result=execution_result["output"])

@app.get("/")
async def root():
    return {"status": "API is running"}