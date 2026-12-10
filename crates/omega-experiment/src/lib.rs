//! Reproducible, in-memory scientific experiment plans.
#![forbid(unsafe_code)]

use cyberforge_omega::{dot, summarize, trapezoid, ComputeError, Summary};
use std::collections::BTreeSet;

pub const MAX_EXPERIMENTS: usize = 32;
pub const MAX_INPUT_VALUES: usize = 200_000;

#[derive(Debug, Clone, PartialEq)]
pub enum Operation {
    Statistics(Vec<f64>),
    Dot { left: Vec<f64>, right: Vec<f64> },
    Integral { samples: Vec<f64>, step: f64 },
}

impl Operation {
    fn input_count(&self) -> Option<usize> {
        match self {
            Self::Statistics(v) | Self::Integral { samples: v, .. } => Some(v.len()),
            Self::Dot { left, right } => left.len().checked_add(right.len()),
        }
    }

    fn evaluate(&self) -> Result<Output, ComputeError> {
        match self {
            Self::Statistics(v) => summarize(v).map(Output::Statistics),
            Self::Dot { left, right } => dot(left, right).map(Output::Scalar),
            Self::Integral { samples, step } => trapezoid(samples, *step).map(Output::Scalar),
        }
    }
}

#[derive(Debug, Clone, PartialEq)]
pub struct Experiment {
    pub id: u64,
    pub operation: Operation,
}

#[derive(Debug, Clone, PartialEq)]
pub enum Output {
    Statistics(Summary),
    Scalar(f64),
}

#[derive(Debug, Clone, PartialEq)]
pub struct Record {
    pub id: u64,
    pub result: Result<Output, ComputeError>,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum PlanError {
    TooManyExperiments,
    InputBudgetExceeded,
    DuplicateId(u64),
}

/// Validate the entire plan before calculating anything. Results are ordered
/// and individual numerical failures are represented explicitly.
pub fn run(plan: &[Experiment]) -> Result<Vec<Record>, PlanError> {
    if plan.len() > MAX_EXPERIMENTS {
        return Err(PlanError::TooManyExperiments);
    }
    let mut seen = BTreeSet::new();
    let mut count = 0usize;
    for experiment in plan {
        if !seen.insert(experiment.id) {
            return Err(PlanError::DuplicateId(experiment.id));
        }
        count = count
            .checked_add(experiment.operation.input_count().ok_or(PlanError::InputBudgetExceeded)?)
            .ok_or(PlanError::InputBudgetExceeded)?;
        if count > MAX_INPUT_VALUES {
            return Err(PlanError::InputBudgetExceeded);
        }
    }
    Ok(plan.iter().map(|e| Record { id: e.id, result: e.operation.evaluate() }).collect())
}

#[cfg(test)]
mod tests {
    use super::*;

    fn stats(id: u64, values: Vec<f64>) -> Experiment {
        Experiment { id, operation: Operation::Statistics(values) }
    }

    #[test]
    fn ordered_and_reproducible() {
        let plan = [stats(9, vec![1.,2.,3.]), stats(2, vec![4.])];
        let result = run(&plan).unwrap();
        assert_eq!(result.iter().map(|r| r.id).collect::<Vec<_>>(), vec![9,2]);
        assert_eq!(run(&plan).unwrap(), result);
    }

    #[test]
    fn scalar_operations() {
        let plan = [
            Experiment { id: 1, operation: Operation::Dot { left: vec![2.,3.], right: vec![4.,5.] } },
            Experiment { id: 2, operation: Operation::Integral { samples: vec![0.,1.,2.], step: 1. } },
        ];
        let result = run(&plan).unwrap();
        assert_eq!(result[0].result, Ok(Output::Scalar(23.)));
        assert_eq!(result[1].result, Ok(Output::Scalar(2.)));
    }

    #[test]
    fn numerical_failures_are_local() {
        let records = run(&[stats(1, vec![]), stats(2, vec![3.])]).unwrap();
        assert_eq!(records[0].result, Err(ComputeError::Empty));
        assert!(records[1].result.is_ok());
    }

    #[test]
    fn duplicate_rejected() {
        assert_eq!(run(&[stats(7,vec![1.]),stats(7,vec![2.])]), Err(PlanError::DuplicateId(7)));
    }

    #[test]
    fn count_limit() {
        let plan: Vec<_> = (0..=MAX_EXPERIMENTS).map(|i| stats(i as u64,vec![1.])).collect();
        assert_eq!(run(&plan),Err(PlanError::TooManyExperiments));
    }

    #[test]
    fn input_limit() {
        let plan = [stats(1, vec![0.;MAX_INPUT_VALUES]),stats(2,vec![1.])];
        assert_eq!(run(&plan),Err(PlanError::InputBudgetExceeded));
    }

    #[test]
    fn empty_plan() {
        assert!(run(&[]).unwrap().is_empty());
    }

    #[test]
    fn dot_budget_counts_both_inputs() {
        let plan = [Experiment { id: 1, operation: Operation::Dot {
            left: vec![1.;100_000], right: vec![1.;100_001],
        }}];
        assert_eq!(run(&plan),Err(PlanError::InputBudgetExceeded));
    }
}
