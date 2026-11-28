const categoryId = new URLSearchParams(window.location.search).get('category');
const status = document.getElementById('quizStatus');
const quiz = document.getElementById('quiz');
const form = document.getElementById('questionForm');
const choicesContainer = document.getElementById('answerChoices');
const nextButton = document.getElementById('nextQuestion');
const progress = document.getElementById('quizProgress');
const progressLabel = document.getElementById('progressLabel');
const results = document.getElementById('results');

async function loadQuiz() {
  try {
    if (!categoryId) {
      throw new Error('No category was selected.');
    }

    const response = await fetch('/api/technical-questions');
    if (!response.ok) {
      throw new Error('Could not load technical questions.');
    }

    const categories = await response.json();
    if (!Array.isArray(categories)) {
      throw new Error('The technical question bank is invalid.');
    }
    const category = categories.find((item) => item.id === categoryId);
    if (!category) {
      throw new Error('This category was not found.');
    }
    if (
      typeof category.name !== 'string' ||
      !Array.isArray(category.questions) ||
      category.questions.length === 0 ||
      !category.questions.every((question) =>
        typeof question.question === 'string' &&
        Array.isArray(question.choices) &&
        question.choices.length === 4 &&
        question.choices.every((choice) => typeof choice === 'string' && choice.trim()) &&
        Number.isInteger(question.correct_answer) &&
        question.correct_answer >= 0 &&
        question.correct_answer < question.choices.length
      )
    ) {
      throw new Error('This category has no valid questions.');
    }

    const questions = category.questions;
    let questionIndex = 0;
    let score = 0;
    const missed = [];

    document.getElementById('categoryName').textContent = category.name;
    progress.max = questions.length;

    function showQuestion() {
      const question = questions[questionIndex];
      document.getElementById('questionText').textContent =
        `Question ${questionIndex + 1}: ${question.question}`;
      progress.value = questionIndex;
      progressLabel.textContent = `${questionIndex} of ${questions.length} questions answered`;
      choicesContainer.replaceChildren();
      nextButton.disabled = true;
      nextButton.textContent = questionIndex === questions.length - 1 ? 'See results' : 'Next question';

      question.choices.forEach((choice, index) => {
        const label = document.createElement('label');
        const input = document.createElement('input');
        input.type = 'radio';
        input.name = 'answer';
        input.value = String(index);
        input.required = true;
        input.addEventListener('change', () => {
          nextButton.disabled = false;
        });
        label.append(input, document.createTextNode(choice));
        choicesContainer.append(label);
      });
    }

    form.addEventListener('submit', (event) => {
      event.preventDefault();
      const selected = form.querySelector('input[name="answer"]:checked');
      if (!selected) {
        status.textContent = 'Select an answer before continuing.';
        return;
      }

      const question = questions[questionIndex];
      if (Number(selected.value) === question.correct_answer) {
        score += 1;
      } else {
        missed.push({ number: questionIndex + 1, question });
      }

      questionIndex += 1;
      if (questionIndex < questions.length) {
        showQuestion();
        return;
      }

      progress.value = questions.length;
      quiz.hidden = true;
      document.getElementById('quizScore').textContent =
        `Score: ${score} out of ${questions.length} (${Math.round(score / questions.length * 100)}%).`;
      const suggestions = document.getElementById('quizSuggestions');
      if (missed.length === 0) {
        const item = document.createElement('li');
        item.textContent = 'You answered every placeholder question correctly. Continue practicing when real questions are available.';
        suggestions.append(item);
      } else {
        missed.forEach(({ number, question: missedQuestion }) => {
          const item = document.createElement('li');
          item.textContent = `Review question ${number}: ${missedQuestion.question} Correct answer: ${missedQuestion.choices[missedQuestion.correct_answer]}.`;
          suggestions.append(item);
        });
      }
      results.hidden = false;
    });

    showQuestion();
    status.textContent = '';
    quiz.hidden = false;
  } catch (error) {
    console.error('Unable to load technical questions:', error);
    status.textContent = `Unable to load questions: ${error.message}`;
  }
}

loadQuiz();
