pipeline {
  agent any

  environment {
    QT_QPA_PLATFORM="offscreen"
  }

  stages {
    stage('Test Setup') {
      steps {
        echo "Setup for Testing..."
        sh 'sudo -E pip3 install pyqt5'
        sh 'sudo -E pip3 install cryptography'
        sh 'sudo -E pip3 install pycryptodome'
        sh 'sudo -E pip3 install pytest'
        sh 'sudo -E pip3 install pytest-mock'
        sh 'sudo -E pip3 install pytest_qt'
        sh 'sudo -E pip3 install buffer'
        sh 'sudo -E pip3 install pipreqs'
        sh 'sudo -E pip3 install pytest-xvfb'
        sh 'sudo -E pip3 install flaky'
      }
    }
    stage('Test Controller') {
      steps {
        echo "Testing Controller..."
        sh 'sudo -E python3 -m pytest ./tests/controller'
      }
    }
    stage('Test Services') {
      steps {
        echo "Testing Services..."
        sh 'sudo -E python3 -m pytest ./tests/services'
      }
    }
    stage('Test Tools') {
      steps {
        echo "Testing Tools..."
        sh 'sudo -E python3 -m pytest ./tests/tools'
      }
    }
//     stage('Test View') {
//       steps {
//         echo "Testing View..."
//         sh 'sudo -E python3 -m pytest ./tests/view'
//       }
//     }
//     stage('Root Tests') {
//       steps {
//         echo "Root Testing..."
//         sh 'sudo -E python3 -m pytest ./tests/test_*.py'
//       }
//     }
  }
}

