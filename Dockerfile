# ElectrumX for Verus + status page for umbrelOS.
#
# Everything fetched here is pinned: git sources by commit, Python packages by version.
# The build ends with a self-test against real mainnet blocks.

FROM python:3.8-slim-bookworm AS build

RUN apt-get update \
	&& apt-get install -y --no-install-recommends build-essential ca-certificates git libleveldb-dev \
	&& rm -rf /var/lib/apt/lists/*

RUN python -m venv /venv
ENV PATH=/venv/bin:$PATH
RUN pip install --no-cache-dir pip==24.3.1 setuptools==75.3.0 wheel==0.45.1

# Native VerusHash module with VerusHash 2.3 (see verushash/README.md). The "verushash" name on
# PyPI is an unrelated package, and VerusCoin/verushashpy has no VerusHash 2.3.
COPY verushash /build/verushash
RUN pip install --no-cache-dir --no-deps --no-build-isolation /build/verushash

COPY requirements.txt /build/requirements.txt
RUN pip install --no-cache-dir -r /build/requirements.txt

# VerusCoin's ElectrumX fork, plus three fixes: hash current (VerusHash 2.2 and 2.3 / PBaaS) headers correctly,
# build the header merkle cache in batches instead of loading every header into memory at once,
# and exit when the server task crashes (it used to hang with its ports closed) so the supervisor restarts it
ARG ELECTRUMX_COMMIT=2281692cb25554429ac8014e7801ef207810b03a
COPY patches /build/patches
RUN set -eux; \
	git clone https://github.com/VerusCoin/electrumx /opt/electrumx; \
	cd /opt/electrumx; \
	git checkout --detach "${ELECTRUMX_COMMIT}"; \
	git apply /build/patches/verus-hash-v2b2.patch /build/patches/batched-header-hashes.patch \
		/build/patches/exit-on-crash.patch; \
	rm -rf .git tests docs contrib

COPY tests /build/tests
COPY app/compact.py app/supervisor.py /build/app/
RUN python /build/tests/selftest.py /opt/electrumx \
	&& python /build/tests/compacttest.py /opt/electrumx /build/app/compact.py \
	&& python /build/tests/supervisortest.py /build/app

FROM python:3.8-slim-bookworm

RUN apt-get update \
	&& apt-get install -y --no-install-recommends libleveldb1d \
	&& rm -rf /var/lib/apt/lists/*

COPY --from=build /venv /venv
COPY --from=build /opt/electrumx /opt/electrumx
COPY app /app

ENV PATH=/venv/bin:$PATH \
	PYTHONUNBUFFERED=1 \
	DB_DIRECTORY=/data/db

USER 1000:1000
EXPOSE 3000 17485
VOLUME /data

CMD ["python", "/app/supervisor.py"]
