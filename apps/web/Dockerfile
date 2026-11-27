FROM node:24-slim AS build

WORKDIR /app

RUN corepack enable pnpm && corepack prepare pnpm@12.4.1 --activate

COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
COPY apps/web/package.json ./apps/web/package.json

RUN pnpm install --frozen-lockfile

COPY apps/web ./apps/web

ARG NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
ENV NEXT_PUBLIC_API_BASE_URL=${NEXT_PUBLIC_API_BASE_URL}

RUN pnpm --filter @a11ypulse/web build

FROM node:24-slim AS runtime

ARG NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
ENV NEXT_PUBLIC_API_BASE_URL=${NEXT_PUBLIC_API_BASE_URL}

WORKDIR /app

RUN corepack enable pnpm && corepack prepare pnpm@12.4.1 --activate

COPY --from=build /app /app

ENV NODE_ENV=production

EXPOSE 3000

CMD ["pnpm", "--filter", "@a11ypulse/web", "start"]
