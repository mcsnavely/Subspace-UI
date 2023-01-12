pipeline {
  agent any

  tools {
    python3 'Python-3.9.2'
  }

  environment {
  }

  stages {
    stage('Test') {
      steps {
        echo "Testing..."
        sh 'python3 -m pytest ${WORKSPACE}/tests'
      }
    }
  }
}

