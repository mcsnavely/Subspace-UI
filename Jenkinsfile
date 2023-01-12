pipeline {
  agent any

  environment {
    QT_QPA_PLATFORM="offscreen"
  }

  stages {
    stage('Test') {
      steps {
        echo "Testing..."
        sh 'sudo export QT_QPA_PLATFORM="offscreen"'
        sh 'sudo pip3 install pyqt5'
        sh 'sudo pip3 install cryptography'
        sh 'sudo pip3 install pycryptodome'
        sh 'sudo pip3 install pytest'
        sh 'sudo pip3 install pytest-mock'
        sh 'sudo pip3 install pytest_qt'
        sh 'sudo pip3 install buffer'
        sh 'sudo pip3 install pipreqs'
        sh 'sudo python3 -m pytest ./tests'
      }
    }
  }
}

