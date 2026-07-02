using{cap.training as db} from '../db/datamodel';

service MyService {

    entity Booksset as projection on db.Books;
    

}