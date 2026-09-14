# wsgi.py -> The boot file a process manager points at; it imports and calls the factory once, it doesn't configure anything itself
from dotenv import load_dotenv

load_dotenv()

from app import create_app

app = create_app()

if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)