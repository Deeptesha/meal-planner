# Use lightweight official Python runtime
FROM python:3.9-slim

# Set working directory inside container
WORKDIR /app

# Copy the micro-app source files
COPY app.py /app/app.py
COPY static /app/static

# Expose the port (Cloud Run will inject PORT environment variable, app.py fallbacks to 8080)
EXPOSE 8080

# Run the web server inside the container
CMD ["python", "app.py", "--server"]
