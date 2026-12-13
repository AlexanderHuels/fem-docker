FROM ghcr.io/opencourant/opencourant@sha256:31f53aab37da92e77831e6d276280cac34dfa9b415d3e3f7d495c3b07b2b8093

LABEL maintainer="Alex"
LABEL org.opencontainers.image.title="opencourant-core"
LABEL org.opencontainers.image.description="OpenCourant solver container"
LABEL org.opencontainers.image.version="latest-20261011"
LABEL org.opencontainers.image.source="https://github.com/OpenCourant/OpenCourant"

RUN ln -s /opt/OpenCourant/exec/anim_to_vtk_linux64_gf /usr/local/bin/anim_to_vtk && \
    ln -s /opt/OpenCourant/exec/th_to_csv_linux64_gf /usr/local/bin/th_to_csv

WORKDIR /work

CMD ["/bin/bash"]
