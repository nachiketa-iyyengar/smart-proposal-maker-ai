FROM node:20-alpine

WORKDIR /app

# Install dependencies
COPY package*.json ./
RUN npm ci

# Copy source
COPY . .

# Ensure public directory exists
RUN mkdir -p public

# Build
ENV NEXT_TELEMETRY_DISABLED=1
ENV NODE_ENV=production
ENV NEXT_PUBLIC_API_URL=http://localhost:8001
ENV NEXT_PUBLIC_WS_URL=ws://localhost:8001

# Build and check for errors
RUN npm run build

# Expose port
EXPOSE 3000

# Start
CMD ["npm", "start"]
