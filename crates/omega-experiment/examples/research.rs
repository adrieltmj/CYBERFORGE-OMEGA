use omega_experiment::{run, Experiment, Operation};

fn main() {
    let plan = [
        Experiment { id: 1, operation: Operation::Statistics(vec![10.,20.,30.,40.,50.]) },
        Experiment { id: 2, operation: Operation::Integral { samples: vec![0.,1.,2.], step: 1. } },
    ];
    for record in run(&plan).expect("valid experiment plan") {
        println!("{}: {:?}", record.id, record.result);
    }
}
