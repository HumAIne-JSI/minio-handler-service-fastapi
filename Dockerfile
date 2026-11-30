# Use the official Python image as the base image
FROM python:3.10

# Set the working directory inside the container
WORKDIR /app

# Copy the requirements file and install dependencies
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

# Copy the rest of the application files to the container
COPY ./app /app/app

# Set the PYTHONPATH to include the working directory (to resolve 'app' imports)

# Expose the port that the app runs on
EXPOSE 8000

# Command to run the FastAPI application with live reload
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]
#CMD ["fastapi", "run", "app/main.py", "--port", "80"]
