FROM oven/bun:1.4.5-alpine@sha256:da816670775f4c2b4e990b6b1847cf5540dcdc721a42033dd331ce7a88ba6a3b AS bun
FROM node:24-alpine@sha256:116b800c3754b440ee0aa3ed2f20f5bf3d99a554bfd9adeea09ea8017f6e85f5 AS build

WORKDIR /app

COPY --from=bun /usr/local/bin/bun /usr/local/bin/bun
COPY package.json bun.lock bunfig.toml ./
ARG TARGETARCH
RUN --mount=type=cache,id=garrisons-bun-1.4.5-alpine-${TARGETARCH},target=/root/.bun/install/cache,sharing=locked \
    bun install --frozen-lockfile

# Check types before copying static assets or reading deployment-specific arguments.
COPY tsconfig.json tsconfig.node.json vite.config.ts ./
COPY public/*.d.ts ./public/
RUN --mount=type=bind,source=src,target=/app/src \
    --mount=type=cache,id=garrisons-frontend-tsc-${TARGETARCH},target=/var/cache/garrisons/tsc,sharing=locked \
    bun run tsc --noEmit --incremental --tsBuildInfoFile /var/cache/garrisons/tsc/portal.tsbuildinfo

COPY . .
ARG VITE_API_BASE_URL
ARG VITE_BUSINESS_TIMEZONE
RUN bun run vite build

FROM alpine:3.23@sha256:469c9ea410b9215eaee7976ba6c0639039b444be8e5d638f7abbada189971eb2 AS dist
COPY --from=build /app/dist /dist

FROM build AS preview
EXPOSE 3000
CMD ["bun", "run", "preview", "--host", "0.0.0.0", "--port", "3000"]
