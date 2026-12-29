FROM node:22-bookworm-slim
WORKDIR /app
RUN npm install --global npm@11.21.3 && chown node:node /app
COPY --chown=node:node package.json package-lock.json ./
USER node
RUN npm ci --include=dev
COPY --chown=node:node . .
EXPOSE 5173
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]
