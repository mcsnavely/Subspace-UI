pipeline {
  agent any

  stages {
    stage('Test') {
      steps {
        echo "Testing..."
        sh 'python3 -m ensurepip --upgrade'
        sh 'pip install pyqt5'
        sh 'pip install cryptography'
        sh 'pip install pycryptodome'
        sh 'pip install pytest'
        sh 'pip install pytest-mock'
        sh 'pip install pytest-qt'
        sh 'pip install buffer'
        sh 'pip install pipreqs'
        sh 'python3 -m pytest ${WORKSPACE}/tests'
      }
    }
  }
}

