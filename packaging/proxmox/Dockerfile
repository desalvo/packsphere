FROM debian:13-slim
COPY packsphere.deb /tmp/packsphere.deb
COPY setup.sh first-boot.sh packsphere.service packsphere-init.service packsphere-task@.service nginx.conf /tmp/lxc/
RUN bash /tmp/lxc/setup.sh && rm -rf /tmp/lxc /tmp/packsphere.deb
CMD ["/sbin/init"]
