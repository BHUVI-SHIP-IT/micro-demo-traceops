#!/bin/bash
set -e

CLUSTER_NAME="microservices-demo"

# Function to build and load
build_and_load() {
  SERVICE=$1
  CONTEXT=$2
  DOCKERFILE=$3

  echo "--------------------------------------------------"
  echo "Processing $SERVICE..."
  
  echo "Building $SERVICE..."
  if [ -z "$DOCKERFILE" ]; then
    docker build -t $SERVICE $CONTEXT
  else
    docker build -t $SERVICE -f $CONTEXT/$DOCKERFILE $CONTEXT
  fi

  echo "Loading $SERVICE into kind cluster $CLUSTER_NAME..."
  kind load docker-image $SERVICE --name $CLUSTER_NAME
}

# Build services
# Correct contexts based on exploration
build_and_load "emailservice" "src/emailservice"
build_and_load "productcatalogservice" "src/productcatalogservice"
build_and_load "recommendationservice" "src/recommendationservice"
build_and_load "shippingservice" "src/shippingservice"
build_and_load "checkoutservice" "src/checkoutservice"
build_and_load "paymentservice" "src/paymentservice"
build_and_load "currencyservice" "src/currencyservice"
# Context is src/cartservice/src for cartservice
build_and_load "cartservice" "src/cartservice/src" "Dockerfile" 
build_and_load "frontend" "src/frontend"
build_and_load "adservice" "src/adservice"
build_and_load "sample-app" "src/sample_app"

echo "All images built and loaded successfully."
