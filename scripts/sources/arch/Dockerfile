FROM archlinux:base@sha256:ff915a70e9b20e35d4bd0b596df4d5955ad252c3df03b9fcc8f71890ea5ae334
COPY archiso/pacman.conf /tmp/pacman.conf
RUN pacman --config /tmp/pacman.conf -Syu --needed --noconfirm archlinux-keyring base-devel git mercurial \
    && pacman -Scc --noconfirm && useradd -m collector
COPY --chmod=644 scripts/sources/arch/collect.sh /usr/local/bin/collect
USER collector
WORKDIR /home/collector
ENTRYPOINT ["/bin/bash", "/usr/local/bin/collect"]
