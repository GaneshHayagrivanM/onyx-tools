;;; ONYX_TOOLS.LSP - API Adapter for AutoCAD
;;; =========================================================

;;; Create Wall
;;; Draws a thick polyline representing a wall
(defun onyx:create_wall (p1 p2 width / old_osmode old_clayer)
  (setq old_osmode (getvar "OSMODE"))
  (setq old_clayer (getvar "CLAYER"))
  (setvar "OSMODE" 0)
  
  (command "_.LAYER" "M" "WALL" "")
  (command "_.PLINE" p1 "W" width width p2 "")
  
  (setvar "OSMODE" old_osmode)
  (setvar "CLAYER" old_clayer)
  (princ)
)

;;; Create Room
;;; Draws a rectangle with line width for a room, optionally inserting a door
;;; door_side: "top", "bottom", "left", "right" or "none"
;;; door_width: width of the door
(defun onyx:create_room (p1 p2 width door_side door_width / old_osmode old_clayer min_x max_x min_y max_y pt1 pt2 pt3 pt4 door_p1 door_p2 mid_wall temp_pt)
  (setq old_osmode (getvar "OSMODE"))
  (setq old_clayer (getvar "CLAYER"))
  (setvar "OSMODE" 0)
  
  (command "_.LAYER" "M" "ROOM" "")
  (command "_.RECTANG" "W" width p1 p2)
  (setq room_ent (entlast))

  ;; Parse door_side if it's not "none"
  (if (and (/= door_side nil) (/= (strcase door_side) "NONE"))
    (progn
      ;; Calculate coordinates
      (setq min_x (min (car p1) (car p2)))
      (setq max_x (max (car p1) (car p2)))
      (setq min_y (min (cadr p1) (cadr p2)))
      (setq max_y (max (cadr p1) (cadr p2)))
      
      (cond 
        ((= (strcase door_side) "BOTTOM")
           ;; Bottom wall: from (min_x, min_y) to (max_x, min_y)
           ;; Midpoint
           (setq mid_wall (list (/ (+ min_x max_x) 2.0) min_y))
           (setq door_p1 (list (- (car mid_wall) (/ door_width 2.0)) min_y))
           (setq door_p2 (list (+ (car mid_wall) (/ door_width 2.0)) min_y))
           ;; Inward swing point (center of room)
           (setq temp_pt (list (car mid_wall) (+ min_y 10.0))) 
        )
        ((= (strcase door_side) "TOP")
           ;; Top wall: from (min_x, max_y) to (max_x, max_y)
           (setq mid_wall (list (/ (+ min_x max_x) 2.0) max_y))
           ;; Note: For top wall, to keep door swing consistent (inward), we need to be careful about p1/p2 order
           (setq door_p1 (list (+ (car mid_wall) (/ door_width 2.0)) max_y))
           (setq door_p2 (list (- (car mid_wall) (/ door_width 2.0)) max_y))
           (setq temp_pt (list (car mid_wall) (- max_y 10.0)))
        )
        ((= (strcase door_side) "LEFT")
           ;; Left wall: (min_x, min_y) to (min_x, max_y)
           (setq mid_wall (list min_x (/ (+ min_y max_y) 2.0)))
           (setq door_p1 (list min_x (+ (cadr mid_wall) (/ door_width 2.0))))
           (setq door_p2 (list min_x (- (cadr mid_wall) (/ door_width 2.0))))
           (setq temp_pt (list (+ min_x 10.0) (cadr mid_wall)))
        )
        ((= (strcase door_side) "RIGHT")
           ;; Right wall: (max_x, min_y) to (max_x, max_y)
           (setq mid_wall (list max_x (/ (+ min_y max_y) 2.0)))
           (setq door_p1 (list max_x (- (cadr mid_wall) (/ door_width 2.0))))
           (setq door_p2 (list max_x (+ (cadr mid_wall) (/ door_width 2.0))))
           (setq temp_pt (list (- max_x 10.0) (cadr mid_wall)))
        )
      )
      
      ;; If we calculated points, break wall and insert door
      (if (and door_p1 door_p2)
        (progn
           ;; Break the rectangle at the door opening
           ;; Use "F" (First point) option of BREAK to ensure precise points on the polyline
           ;; Pass (list room_ent p1) to ensure selection works reliably
           (command "_.BREAK" (list room_ent p1) "F" door_p1 door_p2)
           
           ;; Insert the door symbol
           (onyx:insert_door door_p1 door_p2 temp_pt)
        )
      )
    )
  )
  
  (setvar "OSMODE" old_osmode)
  (setvar "CLAYER" old_clayer)
  (princ)
)

;;; Insert Door
;;; Adapted from DOOR.LSP C:D1
;;; Draws a door swing
(defun onyx:insert_door (p1 p2 side / dis wid ang angside p3 p4 old_osmode old_clayer)
  (setq old_osmode (getvar "OSMODE"))
  (setq old_clayer (getvar "CLAYER"))
  (setvar "OSMODE" 0)
  
  (setq dis (distance p1 p2))
  (setq ang (angle p1 p2))

  ;; Logic from DOOR.LSP to determine angside
  (if (< ang (angle p1 side))
   (setq angside    (/ pi 2) )
   (setq angside (- (/ pi 2)))
  )
  (if  (>= (- (angle p1 side) ang) pi)
   (setq angside (- (/ pi 2)))
  )
  (if  (>= (- ang (angle p1 side) ) pi)
   (setq angside (/ pi 2))
  )

  (setq p3 (polar p2 (+ ang angside) dis) )
  (setq p4 (polar p1 (+ ang angside) dis) )
  (setq wid (/ dis 40))

  (command "_.LAYER" "M" "DOOR" "") 
  (command "_.PLINE" p1 "A" "D" p4 p3 "L" p2 
                   (polar p2 (+ ang pi) wid) 
                   (polar p3 (+ ang pi) wid) 
  "")

  (setvar "OSMODE" old_osmode)
  (setvar "CLAYER" old_clayer)
  (princ)
)

;;; Insert Window
;;; Draws a simple window representation
(defun onyx:insert_window (p1 p2 width / half_width ang p1a p1b p2a p2b old_osmode)
  (setq old_osmode (getvar "OSMODE"))
  (setvar "OSMODE" 0)

  (setq half_width (/ width 2.0))
  (setq ang (angle p1 p2))
  (setq p1a (polar p1 (+ ang (/ pi 2)) half_width))
  (setq p1b (polar p1 (- ang (/ pi 2)) half_width))
  (setq p2a (polar p2 (+ ang (/ pi 2)) half_width))
  (setq p2b (polar p2 (- ang (/ pi 2)) half_width))
  
  (command "_.LAYER" "M" "WINDOW" "")
  (command "_.PLINE" p1a p2a p2b p1b "C")
  ;; Draw glass line in middle
  (command "_.LINE" p1 p2 "")
  
  (setvar "OSMODE" old_osmode)
  (princ)
)

;;; Place Furniture
;;; Inserts a block at a location with rotation
(defun onyx:place_furniture (block_name position rotation / old_osmode)
  (setq old_osmode (getvar "OSMODE"))
  (setvar "OSMODE" 0)
  
  (command "_.LAYER" "M" "FURNITURE" "")
  ;; Check if block exists, if not, maybe draw a placeholder?
  ;; For now assume block exists or let command fail gracefully-ish
  (command "_.INSERT" block_name position 1.0 1.0 rotation)
  
  (setvar "OSMODE" old_osmode)
  (princ)
)


;;; Create Annotation
;;; Creates a text label at the specified point
(defun onyx:create_annotation (pt text height rotation / old_osmode)
  (setq old_osmode (getvar "OSMODE"))
  (setvar "OSMODE" 0)
  
  (command "_.LAYER" "M" "ANNOTATION" "")
  ;; Use MTEXT for robust text creation
  (command "_.MTEXT" pt "H" height "R" rotation pt text "")
  
  (setvar "OSMODE" old_osmode)
  (princ)
)

(princ "\nOnyx Tools Loaded. Ready for API calls.")

;;; Helper: Point to JSON Array string
(defun onyx:point_to_json (pt / x y z)
  (setq x (rtos (car pt) 2 2))
  (setq y (rtos (cadr pt) 2 2))
  (setq z (caddr pt))
  (if z
    (strcat "[" x "," y "," (rtos z 2 2) "]")
    (strcat "[" x "," y "]")
  )
)

;;; Refresh State
;;; Scans the drawing for relevant entities and returns a JSON string
;;; representing the current state (bounds and entities).
;;; If filename is provided, writes the JSON to that file.
(defun onyx:refresh_state (filename / ss i ent ent_data layer type output_list final_json min_x min_y max_x max_y update_bounds process_pt pt1 pt2 vertices v_node j pt_start pt_end closed block_name rotation entity_type content item_str file_handle)
  (setq output_list (list))
  
  ;; Initialize bounds with nil inside the function
  (setq min_x nil min_y nil max_x nil max_y nil)
  
  ;; Helper to update bounds
  ;; We define it locally if possible, or just inline the logic. 
  ;; Since local functions are tricky in older Lisp, I'll inline the logic or use a lambda if supported, 
  ;; but simple inline is safest for AutoLISP compatibility.
  
  ;; 1. Get all entities on relevant layers (we accept all layers and default to wall if unknown)
  (setq ss (ssget "X" '((0 . "LINE,LWPOLYLINE,POLYLINE,INSERT,TEXT,MTEXT"))))
  
  (if ss
    (progn
      (setq i 0)
      (repeat (sslength ss)
        (setq ent (ssname ss i))
        (setq ent_data (entget ent))
        (setq layer (cdr (assoc 8 ent_data)))
        (setq type (cdr (assoc 0 ent_data)))
        (setq item_str "")
        
        ;; --- HANDLE LINES ---
        (if (= type "LINE")
          (progn
            (setq pt1 (cdr (assoc 10 ent_data)))
            (setq pt2 (cdr (assoc 11 ent_data)))
            
            ;; Update bounds
            (progn
              (if (or (null min_x) (< (car pt1) min_x)) (setq min_x (car pt1)))
              (if (or (null min_y) (< (cadr pt1) min_y)) (setq min_y (cadr pt1)))
              (if (or (null max_x) (> (car pt1) max_x)) (setq max_x (car pt1)))
              (if (or (null max_y) (> (cadr pt1) max_y)) (setq max_y (cadr pt1)))
              (if (or (null min_x) (< (car pt2) min_x)) (setq min_x (car pt2)))
              (if (or (null min_y) (< (cadr pt2) min_y)) (setq min_y (cadr pt2)))
              (if (or (null max_x) (> (car pt2) max_x)) (setq max_x (car pt2)))
              (if (or (null max_y) (> (cadr pt2) max_y)) (setq max_y (cadr pt2)))
            )
            
            ;; Auto-fix layer for single lines placed on DOOR by mistake
            (if (wcmatch (strcase layer) "*DOOR*")
              (progn
                (setq ent_data (subst (cons 8 "WALL") (assoc 8 ent_data) ent_data))
                (entmod ent_data)
                (setq layer "WALL")
              )
            )
            ;; Determine type based on layer
            (setq entity_type "wall")
            (if (wcmatch (strcase layer) "*DOOR*") (setq entity_type "door"))
            (if (wcmatch (strcase layer) "*WINDOW*") (setq entity_type "window"))
            
            (setq item_str (strcat "{\"type\": \"" entity_type "\", \"start\": " (onyx:point_to_json pt1) ", \"end\": " (onyx:point_to_json pt2) ", \"layer\": \"" layer "\"}"))
          )
        )

        ;; --- HANDLE POLYLINES (LWPOLYLINE) ---
        (if (= type "LWPOLYLINE")
          (progn
            ;; Collect vertices
            (setq vertices (list))
            (foreach item ent_data
              (if (= (car item) 10)
                (setq vertices (cons (cdr item) vertices))
              )
            )
            (setq vertices (reverse vertices)) ;; Correct order
             
            ;; Check if closed (DXF 70 bit 1)
            (setq closed (= (logand (cdr (assoc 70 ent_data)) 1) 1))
            
            ;; Check for arc to verify if it's actually a door
            (setq has_arc nil)
            (foreach item ent_data
              (if (and (= (car item) 42) (/= (cdr item) 0.0))
                  (setq has_arc T)
              )
            )
            ;; Auto-fix layer for polylines on DOOR without an arc (likely a wall/room)
            (if (and (wcmatch (strcase layer) "*DOOR*") (not has_arc))
              (progn
                (setq ent_data (subst (cons 8 "WALL") (assoc 8 ent_data) ent_data))
                (entmod ent_data)
                (setq layer "WALL")
              )
            )
            ;; Determine type based on layer
            (setq entity_type "wall")
            (if (wcmatch (strcase layer) "*DOOR*") (setq entity_type "door"))
            (if (wcmatch (strcase layer) "*WINDOW*") (setq entity_type "window"))
            
            ;; Iterate through vertices to creating wall segments
            (setq j 0)
            (if (> (length vertices) 1)
              (repeat (if closed (length vertices) (- (length vertices) 1))
                 (setq pt_start (nth j vertices))
                 (setq pt_end (nth (if (= (+ j 1) (length vertices)) 0 (+ j 1)) vertices))
                 
                 ;; Update bounds for these points
                 (progn
                    (if (or (null min_x) (< (car pt_start) min_x)) (setq min_x (car pt_start)))
                    (if (or (null min_y) (< (cadr pt_start) min_y)) (setq min_y (cadr pt_start)))
                    (if (or (null max_x) (> (car pt_start) max_x)) (setq max_x (car pt_start)))
                    (if (or (null max_y) (> (cadr pt_start) max_y)) (setq max_y (cadr pt_start)))
                    (if (or (null min_x) (< (car pt_end) min_x)) (setq min_x (car pt_end)))
                    (if (or (null min_y) (< (cadr pt_end) min_y)) (setq min_y (cadr pt_end)))
                    (if (or (null max_x) (> (car pt_end) max_x)) (setq max_x (car pt_end)))
                    (if (or (null max_y) (> (cadr pt_end) max_y)) (setq max_y (cadr pt_end)))
                 )

                 (setq seg_str (strcat "{\"type\": \"" entity_type "\", \"start\": " (onyx:point_to_json pt_start) ", \"end\": " (onyx:point_to_json pt_end) ", \"layer\": \"" layer "\"}"))
                 (setq output_list (cons seg_str output_list))
                 
                 (setq j (1+ j))
              )
            )
            ;; Since we added to output_list inside the loop, we don't set item_str here
             (setq item_str "") 
          )
        )
        
        ;; --- HANDLE BLOCKS (INSERT) ---
        (if (= type "INSERT")
          (progn
            (setq pt1 (cdr (assoc 10 ent_data)))
            (setq rotation (cdr (assoc 50 ent_data))) ;; Radians
            (setq block_name (cdr (assoc 2 ent_data)))
            
            ;; Update bounds
            (progn
              (if (or (null min_x) (< (car pt1) min_x)) (setq min_x (car pt1)))
              (if (or (null min_y) (< (cadr pt1) min_y)) (setq min_y (cadr pt1)))
              (if (or (null max_x) (> (car pt1) max_x)) (setq max_x (car pt1)))
              (if (or (null max_y) (> (cadr pt1) max_y)) (setq max_y (cadr pt1)))
            )
            
            ;; Determine type
            (setq entity_type "furniture") ;; Default
            (if (wcmatch (strcase layer) "*DOOR*") (setq entity_type "door"))
            (if (wcmatch (strcase layer) "*WINDOW*") (setq entity_type "window"))
            
            (setq item_str (strcat "{\"type\": \"" entity_type "\", \"block\": \"" block_name "\", \"position\": " (onyx:point_to_json pt1) ", \"rotation\": " (rtos rotation 2 2) ", \"layer\": \"" layer "\"}"))
          )
        )

        ;; --- HANDLE TEXT ---
        (if (or (= type "TEXT") (= type "MTEXT"))
          (progn
             (setq pt1 (cdr (assoc 10 ent_data)))
             (setq content (cdr (assoc 1 ent_data)))
             
             ;; Update bounds
             (progn
               (if (or (null min_x) (< (car pt1) min_x)) (setq min_x (car pt1)))
               (if (or (null min_y) (< (cadr pt1) min_y)) (setq min_y (cadr pt1)))
               (if (or (null max_x) (> (car pt1) max_x)) (setq max_x (car pt1)))
               (if (or (null max_y) (> (cadr pt1) max_y)) (setq max_y (cadr pt1)))
             )
             
             (setq item_str (strcat "{\"type\": \"annotation\", \"text\": \"" content "\", \"position\": " (onyx:point_to_json pt1) ", \"layer\": \"" layer "\"}"))
          )
        )
        
        ;; Add to list if valid item found
        (if (/= item_str "")
            (setq output_list (cons item_str output_list))
        )
        
        (setq i (1+ i))
      )
    )
  )
  
  ;; Default bounds if nothing found
  (if (null min_x)
    (setq min_x 0.0 min_y 0.0 max_x 1000.0 max_y 1000.0)
  )

  ;; Construct Final JSON
  (setq final_json (strcat "{\"bounds\": {\"min\": [" (rtos min_x 2 2) "," (rtos min_y 2 2) "], \"max\": [" (rtos max_x 2 2) "," (rtos max_y 2 2) "]}, \"entities\": ["))
  
  ;; Join entities with commas
  (setq first T)
  (foreach item output_list
    (if first
      (setq first nil)
      (setq final_json (strcat final_json ","))
    )
    (setq final_json (strcat final_json item))
  )
  
  (setq final_json (strcat final_json "]}"))
  
  ;; Write to file if filename is provided
  (if (and filename (/= filename ""))
    (progn
      (setq file_handle (open filename "w"))
      (if file_handle
        (progn
          (write-line final_json file_handle)
          (close file_handle)
        )
        (princ (strcat "\nError: Could not open file for writing: " filename))
      )
    )
  )
  
  final_json
)

;;; Extrude 3D
;;; Converts 2D floor plan to 3D
(defun onyx:extrude_3d (wall_height / ss_walls ss_windows i ent ent_data w w_const w_start wall_solids window_solids door_solids window_height sill_height door_height old_osmode last_ent win_solid delobj_old implicit_doors closed pts p_start p_end d_info p1 p2 hole_w dw ss_doors item)
  (setq old_osmode (getvar "OSMODE"))
  (setvar "OSMODE" 0)
  (setq delobj_old (getvar "DELOBJ"))
  (setvar "DELOBJ" 0)

  (setq wall_solids (list))
  (setq window_solids (list))
  (setq door_solids (list))
  (setq implicit_doors (list))
  
  (setq window_height (* wall_height 0.4))
  (setq sill_height (* wall_height 0.3))
  (setq door_height (* wall_height 0.8))

  ;; 1. Convert Walls and Rooms
  (setq ss_walls (ssget "X" '((0 . "LWPOLYLINE") (8 . "WALL,ROOM"))))
  (if ss_walls
    (progn
      (setq i 0)
      (repeat (sslength ss_walls)
        (setq ent (ssname ss_walls i))
        (setq ent_data (entget ent))
        
        ;; Determine width
        (setq w_const (cdr (assoc 43 ent_data)))
        (setq w_start (cdr (assoc 40 ent_data)))
        (setq w 2.0) ;; default
        (if (and w_const (> w_const 0.0))
            (setq w w_const)
            (if (and w_start (> w_start 0.0))
                (setq w w_start)
            )
        )
        
        ;; Check closed
        (setq closed (= (logand (cdr (assoc 70 ent_data)) 1) 1))
        (if (not closed)
          (progn
            (setq pts (list))
            (foreach item ent_data
              (if (= (car item) 10)
                (setq pts (cons (cdr item) pts))
              )
            )
            (setq pts (reverse pts))
            (if (>= (length pts) 2)
              (progn
                (setq p_start (car pts))
                (setq p_end (last pts))
                (setq implicit_doors (cons (list p_start p_end w) implicit_doors))
              )
            )
            ;; Close it
            (setq ent_data (subst (cons 70 (logior (cdr (assoc 70 ent_data)) 1)) (assoc 70 ent_data) ent_data))
            (entmod ent_data)
            (entupd ent)
          )
        )
        
        (setq last_ent (entlast))
        (command "_.POLYSOLID" "_H" wall_height "_W" w "_J" "_C" "_O" ent)
        
        (if (not (equal last_ent (entlast)))
            (setq wall_solids (cons (entlast) wall_solids))
        )
        (setq i (1+ i))
      )
    )
  )

  ;; 2. Convert Windows
  (setq ss_windows (ssget "X" '((0 . "LWPOLYLINE") (8 . "WINDOW"))))
  (if ss_windows
    (progn
      (setq i 0)
      (repeat (sslength ss_windows)
        (setq ent (ssname ss_windows i))
        
        (setq last_ent (entlast))
        (command "_.EXTRUDE" ent "" window_height)
        
        (if (not (equal last_ent (entlast)))
          (progn
            (setq win_solid (entlast))
            (command "_.MOVE" win_solid "" '(0 0 0) (list 0 0 sill_height))
            (setq window_solids (cons win_solid window_solids))
          )
        )
        (setq i (1+ i))
      )
    )
  )

  ;; 2.5 Convert Doors (Holes)
  (setq ss_doors (ssget "X" '((0 . "LWPOLYLINE") (8 . "DOOR"))))
  (if ss_doors
    (progn
      (setq i 0)
      (repeat (sslength ss_doors)
        (setq ent (ssname ss_doors i))
        (setq ent_data (entget ent))
        (setq pts (list))
        (foreach item ent_data
          (if (= (car item) 10)
            (setq pts (cons (cdr item) pts))
          )
        )
        (setq pts (reverse pts))
        (if (>= (length pts) 3)
          (progn
            (setq p1 (nth 0 pts))
            (setq p2 (nth 2 pts))
            
            (setq last_ent (entlast))
            (command "_.POLYSOLID" "_H" door_height "_W" 10.0 "_J" "_C" p1 p2 "")
            
            (if (not (equal last_ent (entlast)))
              (setq door_solids (cons (entlast) door_solids))
            )
          )
        )
        (setq i (1+ i))
      )
    )
  )
  
  ;; Add implicit doors
  (foreach d_info implicit_doors
    (setq p1 (nth 0 d_info))
    (setq p2 (nth 1 d_info))
    (setq dw (nth 2 d_info))
    (setq hole_w (+ dw 5.0)) ;; Extra thick for clean subtraction
    (setq last_ent (entlast))
    (command "_.POLYSOLID" "_H" door_height "_W" hole_w "_J" "_C" p1 p2 "")
    (if (not (equal last_ent (entlast)))
      (setq door_solids (cons (entlast) door_solids))
    )
  )

  ;; 3. Subtract Windows and Doors from Walls
  (if (> (length wall_solids) 0)
    (progn
      (if (or (> (length window_solids) 0) (> (length door_solids) 0))
        (progn
          (command "_.SUBTRACT")
          (foreach ws wall_solids (command ws))
          (command "")
          
          (if (> (length window_solids) 0) (foreach ws window_solids (command ws)))
          (if (> (length door_solids) 0) (foreach ds door_solids (command ds)))
          (command "")
        )
      )
    )
  )

  ;; 4. Improve View
  (command "_.VPOINT" "1,-1,1")
  (command "_.SHADEMODE" "G")

  (setvar "DELOBJ" delobj_old)
  (setvar "OSMODE" old_osmode)
  (princ "\n3D process complete.")
  (princ)
)

;;; Export STL
;;; Exports all 3D solids to an STL file
(defun onyx:export_stl (filename / ss old_filedia out_path)
  (setq old_filedia (getvar "FILEDIA"))
  (setvar "FILEDIA" 0)    ;; Disable file dialogs
  (setvar "FACETRES" 10.0) ;; High quality STL
  
  (setq ss (ssget "X" '((0 . "3DSOLID"))))
  (if ss
    (progn
      ;; Format path for LISP/AutoCAD
      (setq out_path (vl-string-translate "\\" "/" filename))
      (setq out_path (vl-string-translate "/" "\\" out_path))
      ;; Note: STLOUT expects a standard windows path or properly escaped slashes
      ;; STLOUT automatically overwrites if FILEDIA=0 sometimes, but if it prompts, it might fail.
      ;; We assume Python backend deletes the file before calling.
      (command "_.STLOUT" ss "" "Y" out_path)
    )
    (princ "\nNo 3D Solids found to export.")
  )
  
  (setvar "FILEDIA" old_filedia)
  (princ)
)

(princ)
