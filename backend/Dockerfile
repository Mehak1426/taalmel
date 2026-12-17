# TaalMel Lambda image (used by BOTH the API function and the worker function).
#
# Build context = the REPOSITORY ROOT (infra/template.yaml sets DockerContext: ..),
# because the image needs analysis/, library/ and contracts/ as well as backend/.
#
# Why python:3.12 (Amazon Linux 2023)? librosa needs libsndfile, which the
# soundfile wheel bundles only for glibc >= 2.28. The python:3.11 image is
# Amazon Linux 2 (glibc 2.26) and would need a system libsndfile. The code
# itself runs on Python 3.11 and 3.12, so laptops can stay on 3.11.
# Architecture: x86_64 (set in the SAM template).
FROM public.ecr.aws/lambda/python:3.12

# numba (used by librosa) caches compiled code; Lambda only allows writes in /tmp.
ENV NUMBA_CACHE_DIR=/tmp/numba_cache \
    TAALMEL_LIBRARY_DIR=/var/task/library/moves \
    TAALMEL_COACHING_DIR=/var/task/contracts/coaching \
    TAALMEL_SAMPLES_DIR=/var/task/samples \
    PYTHONDONTWRITEBYTECODE=1

# 1) Dependencies first (this layer is cached until the requirement files change).
COPY analysis/requirements.txt /tmp/req-analysis.txt
COPY backend/requirements.txt /tmp/req-backend.txt
RUN pip install --no-cache-dir -r /tmp/req-analysis.txt -r /tmp/req-backend.txt \
 && python -c "import librosa, soundfile, imageio_ffmpeg; print('ffmpeg:', imageio_ffmpeg.get_ffmpeg_exe())"

# 2) Our code and data.
COPY analysis/src/taalmel_analysis ${LAMBDA_TASK_ROOT}/taalmel_analysis
COPY backend/src/taalmel_backend ${LAMBDA_TASK_ROOT}/taalmel_backend
COPY library/moves ${LAMBDA_TASK_ROOT}/library/moves
COPY contracts/coaching ${LAMBDA_TASK_ROOT}/contracts/coaching
COPY tests/fixtures/sample/manifest.json ${LAMBDA_TASK_ROOT}/samples/manifest.json
COPY tests/fixtures/sample/reference.pose.json tests/fixtures/sample/rehearsal_*.pose.json ${LAMBDA_TASK_ROOT}/samples/

# Default handler = API. The worker function overrides this in template.yaml.
CMD ["taalmel_backend.api.handler.lambda_handler"]
