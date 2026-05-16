FROM ubuntu:22.04

# Avoid prompts from apt
ENV DEBIAN_FRONTEND=noninteractive

# Install system dependencies including ffmpeg for audio processing
RUN apt-get update && apt-get install -y \
    curl \
    git \
    ffmpeg \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Install uv using the standalone installer
RUN curl -LsSf https://astral.sh/uv/install.sh | env UV_INSTALL_DIR="/usr/local/bin" sh

# Set working directory
WORKDIR /app

# Copy requirements file first for layer caching
COPY requirements.txt .

# Create virtual environment with strictly Python 3.10.9
# We use --seed to ensure pip is installed inside the venv
RUN uv python install 3.10.9 && \
    uv venv --seed --python 3.10.9 /app/.venv

# Update PATH so that pip and python use the venv directly
ENV PATH="/app/.venv/bin:$PATH"

# Pre-install torch to allow pip to fetch the bundled CUDA 13 libraries (.so files) that PyTorch needs.
# We also include nvidia-npp-cu13 to satisfy torchcodec's FFmpeg/CUDA requirements.
RUN pip install torch==2.11.0 torchaudio==2.11.0 pytorch-lightning==2.6.1 torchcodec==0.11.1 nvidia-npp-cu13

# Install python dependencies exactly as requested.
RUN pip install -r requirements.txt --no-deps

# Copy the rest of the application source code
COPY . .

# Run the backend server
CMD ["python", "main.py"]
