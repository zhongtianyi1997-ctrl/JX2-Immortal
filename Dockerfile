FROM node:24-bookworm-slim
WORKDIR /app
COPY package.json ./
COPY server/ server/
COPY public/ public/
RUN mkdir data backups && chown node:node data backups
USER node
ENV NODE_ENV=production PORT=3000
EXPOSE 3000
CMD ["node", "server/main.js"]
