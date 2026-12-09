# Dev container for the SO-101 arm with LeRobot.
# Follows the Ubuntu x86 setup at https://wiki.seeedstudio.com/lerobot_so100m_new
# (Ubuntu 22.04, Miniforge, Python 3.12, ffmpeg with libsvtav1),
# but installs upstream huggingface/lerobot instead of the Seeed-Projects fork.

# btop is built from a fork whose branch turns on GPU monitoring for aarch64.
# The branch needs GCC 13, which Ubuntu 22.04 only has through the toolchain PPA.
# libstdc++ and libgcc are linked statically, so the final image does not need
# GCC 13's runtime libraries.
FROM ubuntu:22.04 AS btop-build

ARG BTOP_REPO=https://github.com/shaksternano/btop.git
ARG BTOP_REF=fix/arm-gpu

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends \
        ca-certificates \
        git \
        gpg-agent \
        lowdown \
        make \
        software-properties-common \
    && add-apt-repository -y ppa:ubuntu-toolchain-r/test \
    && apt-get update && apt-get install -y --no-install-recommends gcc-13 g++-13 \
    && rm -rf /var/lib/apt/lists/*

RUN git clone --depth 1 --branch ${BTOP_REF} ${BTOP_REPO} /tmp/btop \
    && make -C /tmp/btop -j"$(nproc)" CC=gcc-13 CXX=g++-13 ADDFLAGS="-static-libstdc++ -static-libgcc" \
    && make -C /tmp/btop install PREFIX=/usr/local DESTDIR=/out

FROM ubuntu:22.04

ARG USERNAME=user
ARG USER_UID=1000
ARG USER_GID=1000
ARG PYTHON_VERSION=3.12
ARG FFMPEG_VERSION=7.1.1
ARG LEROBOT_REPO=https://github.com/huggingface/lerobot.git
# Branch, tag or commit to check out. Leave empty for the default branch.
ARG LEROBOT_REF=v0.7.0
ARG LEROBOT_EXTRAS=feetech,core_scripts,training
ARG WORKSPACE_REPO=https://github.com/shaksternano/debian-workspace.git

ENV DEBIAN_FRONTEND=noninteractive \
    LANG=C.UTF-8 \
    LC_ALL=C.UTF-8 \
    CONDA_DIR=/opt/conda

# build-essential is needed to build evdev (the wiki's tip for minimal Ubuntu 22.04).
# libgl1/libglib2.0-0 are runtime libraries for OpenCV; usbutils and v4l-utils help
# inspect arms and cameras passed through from the host. software-properties-common
# provides add-apt-repository, and gpg-agent lets it import a PPA's signing key.
# inotify-tools lets serial-permissions.sh react as soon as an arm is attached.
# The upgrade pulls in security fixes released after the base image was published.
RUN apt-get update && apt-get upgrade -y \
    && apt-get install -y --no-install-recommends \
        build-essential \
        ca-certificates \
        curl \
        git \
        gpg-agent \
        inotify-tools \
        libegl1 \
        libgl1 \
        libglib2.0-0 \
        software-properties-common \
        sudo \
        usbutils \
        v4l-utils \
        wget \
        zip \
    && rm -rf /var/lib/apt/lists/*

# Non-root user in the dialout and video groups so /dev/ttyACM* and /dev/video*
# are usable when the devices belong to those groups (see serial-permissions.sh).
RUN groupadd --gid ${USER_GID} ${USERNAME} \
    && useradd --uid ${USER_UID} --gid ${USER_GID} -m -s /bin/bash ${USERNAME} \
    && usermod -aG dialout,video,plugdev ${USERNAME} \
    && echo "${USERNAME} ALL=(root) NOPASSWD:ALL" > /etc/sudoers.d/${USERNAME} \
    && chmod 0440 /etc/sudoers.d/${USERNAME}

# Miniforge (x86_64 or aarch64, picked from the build platform).
RUN wget -q "https://github.com/conda-forge/miniforge/releases/latest/download/Miniforge3-Linux-$(uname -m).sh" -O /tmp/miniforge.sh \
    && bash /tmp/miniforge.sh -b -p ${CONDA_DIR} \
    && rm /tmp/miniforge.sh \
    && chown -R ${USER_UID}:${USER_GID} ${CONDA_DIR}

USER ${USERNAME}
WORKDIR /home/${USERNAME}

# The wiki suggests pinning ffmpeg 7.1.1 when the default build lacks libsvtav1.
RUN ${CONDA_DIR}/bin/conda create -y -n lerobot python=${PYTHON_VERSION} \
    && ${CONDA_DIR}/bin/conda install -y -n lerobot -c conda-forge ffmpeg=${FFMPEG_VERSION} \
    && ${CONDA_DIR}/bin/conda clean -afy \
    && ${CONDA_DIR}/envs/lerobot/bin/ffmpeg -hide_banner -encoders | grep -q libsvtav1

ENV PATH=${CONDA_DIR}/envs/lerobot/bin:${CONDA_DIR}/bin:${PATH} \
    CONDA_DEFAULT_ENV=lerobot

RUN git clone ${LEROBOT_REPO} /home/${USERNAME}/lerobot \
    && if [ -n "${LEROBOT_REF}" ]; then git -C /home/${USERNAME}/lerobot checkout ${LEROBOT_REF}; fi

# The PyPI torch wheels for Linux (x86_64 and aarch64) bundle the CUDA runtime, so the GPU works
# when the container is started with --gpus all and the host driver is new enough.
RUN cd /home/${USERNAME}/lerobot \
    && python -m pip install --no-cache-dir -e ".[${LEROBOT_EXTRAS}]"

# Shell setup from debian-workspace (zsh, Oh My Zsh, tmux, screen and its dotfiles).
# These steps mirror its setup.sh. They come after the LeRobot install so changing
# them does not reinstall the Python packages.
USER root
# Ubuntu 22.04 has no fastfetch package, so it comes from the fastfetch PPA.
# Ubuntu 22.04's nvtop package is version 1.2.2, the nvtop PPA provides a newer one.
RUN add-apt-repository -y ppa:zhangsongcui3371/fastfetch \
    && add-apt-repository -y ppa:quentiumyt/nvtop \
    && apt-get update && apt-get install -y --no-install-recommends \
        fastfetch \
        nvtop \
        screen \
        tmux \
        zsh \
        zsh-autosuggestions \
        zsh-syntax-highlighting \
    && rm -rf /var/lib/apt/lists/* \
    && usermod -s /usr/bin/zsh ${USERNAME}
COPY --from=btop-build /out/usr/local/ /usr/local/
USER ${USERNAME}

# Oh My Zsh update checks are disabled because the image is rebuilt to update it.
# The grep fails the build if the template's commented-out setting ever changes.
RUN git clone ${WORKSPACE_REPO} /home/${USERNAME}/.workspace-setup \
    && CHSH=no RUNZSH=no sh -c "$(curl -fsSL https://raw.githubusercontent.com/ohmyzsh/ohmyzsh/master/tools/install.sh)" "" --unattended \
    && cp /home/${USERNAME}/.workspace-setup/templates/.zshrc /home/${USERNAME}/ \
    && sed -i "s/^# zstyle ':omz:update' mode disabled/zstyle ':omz:update' mode disabled/" /home/${USERNAME}/.zshrc \
    && grep -q "^zstyle ':omz:update' mode disabled" /home/${USERNAME}/.zshrc \
    && mkdir -p /home/${USERNAME}/.oh-my-zsh/custom/themes \
    && cp /home/${USERNAME}/.workspace-setup/templates/debian.zsh-theme /home/${USERNAME}/.oh-my-zsh/custom/themes/ \
    && cp /home/${USERNAME}/.workspace-setup/templates/.tmux.conf /home/${USERNAME}/

# Activate the env in interactive shells. Runs after .zshrc is copied so the
# conda hook is not overwritten.
RUN ${CONDA_DIR}/bin/conda init bash zsh \
    && echo "conda activate lerobot" >> /home/${USERNAME}/.bashrc \
    && echo "conda activate lerobot" >> /home/${USERNAME}/.zshrc

# Keep shell history in a directory that devcontainer.json bind-mounts from
# the host, so it survives rebuilds. The directory is mounted, not the files, because
# both shells can replace the file when they rewrite history, which breaks a
# single-file mount. Both shells load history after their rc file finishes, so
# setting HISTFILE at the end works.
RUN mkdir -p /home/${USERNAME}/.shell_history \
    && echo 'HISTFILE="$HOME/.shell_history/.bash_history"' >> /home/${USERNAME}/.bashrc \
    && echo 'HISTFILE="$HOME/.shell_history/.zsh_history"' >> /home/${USERNAME}/.zshrc

# Watches /dev and gives the dialout group access to the arms' serial devices.
# devcontainer.json starts it from postStartCommand.
COPY --chmod=755 serial-permissions.sh /usr/local/bin/serial-permissions.sh

WORKDIR /home/${USERNAME}/lerobot
CMD ["zsh"]
